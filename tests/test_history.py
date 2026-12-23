import pytest

from services.api.app.history import (
    get_investigation,
    list_investigations,
    save_investigation,
)


def test_full_evidence_survives_a_new_database_connection(tmp_path):
    database = tmp_path / "history.sqlite3"
    result = {
        "status": "verified_in_simulator",
        "summary": "A quoted summary: 'example'.",
        "evidence": [{"tool": "replay", "result": {"http_status": 200}}],
        "external_action_taken": False,
    }

    saved_id = save_investigation(result, "deterministic", database)
    saved = get_investigation(saved_id, database)

    assert saved["result"] == result
    assert saved["mode"] == "deterministic"
    assert list_investigations(path=database)[0]["id"] == saved_id


def test_missing_record_returns_none(tmp_path):
    assert get_investigation(
        "missing", tmp_path / "history.sqlite3"
    ) is None


def test_lookup_treats_id_as_data(tmp_path):
    database = tmp_path / "history.sqlite3"
    save_investigation(
        {"status": "escalated", "summary": "Needs review."},
        "gemini",
        database,
    )

    assert get_investigation("' OR 1=1 --", database) is None
    assert len(list_investigations(path=database)) == 1


def test_history_limit_is_enforced(tmp_path):
    database = tmp_path / "history.sqlite3"
    for index in range(3):
        save_investigation(
            {"status": "escalated", "summary": str(index)},
            "deterministic",
            database,
        )

    assert len(list_investigations(limit=2, path=database)) == 2
    with pytest.raises(ValueError):
        list_investigations(limit=101, path=database)
