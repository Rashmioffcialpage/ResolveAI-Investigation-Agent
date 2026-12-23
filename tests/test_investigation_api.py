from fastapi.testclient import TestClient

from services.api.app.main import app

client = TestClient(app)


def test_health_identifies_demo_mode():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["mode"] == "deterministic_demo"


def test_investigation_returns_verified_evidence():
    response = client.post(
        "/investigations",
        json={"customer_id": "demo-logistics"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "verified_in_simulator"
    assert result["external_action_taken"] is False
    assert len(result["evidence"]) == 4
    assert result["proposed_payload"]["order_id"] == "ORD-1001"


def test_unknown_customer_is_rejected():
    response = client.post(
        "/investigations",
        json={"customer_id": "another-customer"},
    )

    assert response.status_code == 422


def test_caller_cannot_supply_a_replay_destination():
    response = client.post(
        "/investigations",
        json={
            "customer_id": "demo-logistics",
            "url": "https://example.com",
        },
    )

    assert response.status_code == 422
