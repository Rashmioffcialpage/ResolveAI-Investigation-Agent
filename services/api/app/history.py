"""Local investigation persistence. No authentication or tenant isolation yet."""

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
DB_PATH = ROOT / "storage/resolveai.sqlite3"


def connect(path=None):
    destination = Path(path) if path is not None else DB_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(destination, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS investigations (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            mode TEXT NOT NULL,
            status TEXT NOT NULL,
            summary TEXT NOT NULL,
            result_json TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def save_investigation(result: dict, mode: str, path=None) -> str:
    investigation_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    encoded = json.dumps(result, allow_nan=False)

    with closing(connect(path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO investigations
                    (id, created_at, mode, status, summary, result_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    investigation_id,
                    created_at,
                    mode,
                    result["status"],
                    result["summary"],
                    encoded,
                ),
            )

    return investigation_id


def list_investigations(limit=20, path=None) -> list[dict]:
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("History limit must be between 1 and 100.")

    with closing(connect(path)) as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, mode, status, summary
            FROM investigations
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_investigation(investigation_id: str, path=None) -> dict | None:
    with closing(connect(path)) as conn:
        row = conn.execute(
            """
            SELECT id, created_at, mode, result_json
            FROM investigations WHERE id = ?
            """,
            (investigation_id,),
        ).fetchone()

    if row is None:
        return None

    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "mode": row["mode"],
        "result": json.loads(row["result_json"]),
    }
