"""Check the running Docker stack without making Gemini requests."""

import json
import os
from urllib.request import Request, urlopen

BASE_URL = os.environ.get(
    "RESOLVEAI_SMOKE_URL", "http://127.0.0.1:5175"
).rstrip("/")


def request(path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    headers = {} if body is None else {"Content-Type": "application/json"}
    req = Request(BASE_URL + path, data=body, headers=headers)
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def main():
    with urlopen(BASE_URL + "/", timeout=15) as response:
        html = response.read().decode()
        assert response.status == 200
        assert 'id="root"' in html
    print("PASS — Frontend HTML is served")

    assert request("/api/health")["status"] == "ok"
    print("PASS — Frontend proxy reaches the API")

    result = request(
        "/api/investigations",
        {"customer_id": "demo-logistics"},
    )
    assert result["status"] == "verified_in_simulator"
    assert result["external_action_taken"] is False
    assert result["proposed_payload"] == {
        "order_id": "ORD-1001",
        "status": "delivered",
    }
    investigation_id = result["investigation_id"]
    print("PASS — Deterministic investigation verifies the correction")

    history = request("/api/history")["investigations"]
    assert investigation_id in {row["id"] for row in history}

    saved = request(f"/api/history/{investigation_id}")
    assert saved["mode"] == "deterministic"
    assert saved["result"]["evidence"] == result["evidence"]
    assert saved["result"]["proposed_payload"] == result["proposed_payload"]
    print("PASS — History preserves the investigation and evidence")

    approval_path = f"/api/history/{investigation_id}/approve-export"
    payload = {"approved": True, "reviewer_label": "Docker smoke test"}
    artifact = request(approval_path, payload)

    assert artifact["investigation_id"] == investigation_id
    assert artifact["approval_scope"] == "export_proposal_only"
    assert artifact["production_change_applied"] is False
    assert artifact["proposed_payload"] == result["proposed_payload"]
    assert request(approval_path, payload) == artifact
    print("PASS — Approved export is recorded and repeatable")
    print("No Gemini request was made. One synthetic investigation was saved.")


if __name__ == "__main__":
    main()
