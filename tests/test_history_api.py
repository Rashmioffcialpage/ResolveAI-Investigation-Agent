from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from services.api.app import history, main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "DB_PATH", tmp_path / "history.sqlite3")


def test_investigation_is_saved_and_can_be_reopened(monkeypatch):
    response = client.post(
        "/investigations", json={"customer_id": "demo-logistics"}
    )
    assert response.status_code == 200
    created = response.json()
    saved_id = created["investigation_id"]

    def must_not_run(*args, **kwargs):
        raise AssertionError("Reopening history must not investigate again.")

    monkeypatch.setattr(main, "investigate", must_not_run)
    monkeypatch.setattr(main, "investigate_ai", must_not_run)

    listing = client.get("/history")
    assert listing.status_code == 200
    assert listing.json()["investigations"][0]["id"] == saved_id

    reopened = client.get(f"/history/{saved_id}")
    assert reopened.status_code == 200
    saved = reopened.json()
    assert saved["mode"] == "deterministic"
    assert saved["result"] == {
        key: value for key, value in created.items()
        if key != "investigation_id"
    }


def test_unknown_saved_id_returns_404():
    response = client.get(f"/history/{uuid4()}")
    assert response.status_code == 404


def test_invalid_history_limit_is_rejected():
    response = client.get("/history?limit=101")
    assert response.status_code == 422
