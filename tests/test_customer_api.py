import json
from pathlib import Path

from fastapi.testclient import TestClient

from services.customer_api.main import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def test_schema_mismatch_is_reproducible():
    case = json.loads(
        (ROOT / "evals/cases/schema_mismatch.json").read_text()
    )
    response = client.post(
        case["request"]["path"],
        json=case["request"]["body"],
    )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(
        error["loc"] == ["body", "order_id"]
        and error["type"] == "missing"
        for error in errors
    )


def test_corrected_payload_is_accepted():
    response = client.post(
        "/webhooks/delivery",
        json={"order_id": "ORD-1001", "status": "delivered"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "accepted": True,
        "order_id": "ORD-1001",
        "status": "delivered",
    }


def test_unknown_status_is_rejected():
    response = client.post(
        "/webhooks/delivery",
        json={"order_id": "ORD-1001", "status": "teleported"},
    )

    assert response.status_code == 422
