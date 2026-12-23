import pytest

from services.api.app import history


@pytest.fixture(autouse=True)
def isolate_history_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        history,
        "DB_PATH",
        tmp_path / "test-history.sqlite3",
    )
