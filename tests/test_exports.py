import pytest

from services.api.app.exports import approve_export
from services.api.app.history import save_investigation


def save(database, status="verified_in_simulator"):
    return save_investigation(
        {
            "status": status,
            "summary": "Synthetic investigation.",
            "proposed_payload": {
                "order_id": "ORD-1001",
                "status": "delivered",
            },
            "external_action_taken": False,
        },
        "deterministic",
        database,
    )


def test_approval_records_scope_and_exact_payload(tmp_path):
    database = tmp_path / "history.sqlite3"
    saved_id = save(database)

    artifact = approve_export(saved_id, "Demo reviewer", database)

    assert artifact["investigation_id"] == saved_id
    assert artifact["approval_scope"] == "export_proposal_only"
    assert artifact["production_change_applied"] is False
    assert artifact["proposed_payload"]["order_id"] == "ORD-1001"
    assert artifact["reviewer_label"] == "Demo reviewer"


def test_repeat_approval_returns_original_snapshot(tmp_path):
    database = tmp_path / "history.sqlite3"
    saved_id = save(database)

    first = approve_export(saved_id, "First reviewer", database)
    second = approve_export(saved_id, "Second reviewer", database)

    assert second == first


def test_escalated_investigation_cannot_be_exported(tmp_path):
    database = tmp_path / "history.sqlite3"
    saved_id = save(database, status="escalated")

    with pytest.raises(ValueError, match="Only verified"):
        approve_export(saved_id, "Demo reviewer", database)


def test_unknown_investigation_cannot_be_exported(tmp_path):
    with pytest.raises(LookupError):
        approve_export(
            "missing", "Demo reviewer",
            tmp_path / "history.sqlite3",
        )


def test_empty_reviewer_label_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Reviewer label"):
        approve_export("unused", "   ", tmp_path / "history.sqlite3")
