from fastapi.testclient import TestClient

from services.api.app.history import save_investigation
from services.api.app.main import app

client = TestClient(app)


def save(status="verified_in_simulator"):
    return save_investigation(
        {
            "status": status,
            "summary": "Synthetic test.",
            "proposed_payload": {
                "order_id": "ORD-1001",
                "status": "delivered",
            },
            "external_action_taken": False,
        },
        "deterministic",
    )


def test_explicit_approval_returns_export():
    saved_id = save()
    response = client.post(
        f"/history/{saved_id}/approve-export",
        json={"approved": True, "reviewer_label": "Demo reviewer"},
    )

    assert response.status_code == 200
    artifact = response.json()
    assert artifact["investigation_id"] == saved_id
    assert artifact["production_change_applied"] is False


def test_false_confirmation_is_rejected():
    saved_id = save()
    response = client.post(
        f"/history/{saved_id}/approve-export",
        json={"approved": False, "reviewer_label": "Demo reviewer"},
    )
    assert response.status_code == 400


def test_string_confirmation_is_not_coerced():
    saved_id = save()
    response = client.post(
        f"/history/{saved_id}/approve-export",
        json={"approved": "true", "reviewer_label": "Demo reviewer"},
    )
    assert response.status_code == 422


def test_escalated_result_cannot_be_approved_for_export():
    saved_id = save("escalated")
    response = client.post(
        f"/history/{saved_id}/approve-export",
        json={"approved": True, "reviewer_label": "Demo reviewer"},
    )
    assert response.status_code == 409
