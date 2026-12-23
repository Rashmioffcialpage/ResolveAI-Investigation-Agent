"""Approved proposal exports for the local, unauthenticated demo."""

from contextlib import closing
from datetime import datetime, timezone
import json
from uuid import uuid4

from services.api.app.history import connect


def approve_export(investigation_id: str, reviewer_label: str, path=None):
    label = reviewer_label.strip()
    if not 1 <= len(label) <= 100:
        raise ValueError("Reviewer label must contain 1–100 characters.")

    with closing(connect(path)) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS approved_exports (
                    id TEXT PRIMARY KEY,
                    investigation_id TEXT NOT NULL UNIQUE,
                    approved_at TEXT NOT NULL,
                    reviewer_label TEXT NOT NULL,
                    artifact_json TEXT NOT NULL
                )
            """)

        # Serialize approval creation and prevent duplicate exports.
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """
                SELECT artifact_json FROM approved_exports
                WHERE investigation_id = ?
                """,
                (investigation_id,),
            ).fetchone()
            if existing:
                return json.loads(existing["artifact_json"])

            saved = conn.execute(
                "SELECT result_json FROM investigations WHERE id = ?",
                (investigation_id,),
            ).fetchone()
            if saved is None:
                raise LookupError("Investigation not found.")

            result = json.loads(saved["result_json"])
            payload = result.get("proposed_payload")
            if (
                result.get("status") != "verified_in_simulator"
                or not isinstance(payload, dict)
                or not payload
            ):
                raise ValueError("Only verified proposals can be exported.")

            artifact = {
                "export_id": str(uuid4()),
                "investigation_id": investigation_id,
                "approved_at": datetime.now(timezone.utc).isoformat(),
                "reviewer_label": label,
                "approval_scope": "export_proposal_only",
                "production_change_applied": False,
                "proposed_payload": payload,
                "investigation": result,
                "notice": (
                    "Verified only in the local simulator. "
                    "The reviewer label is self-reported, not authenticated."
                ),
            }
            conn.execute(
                """
                INSERT INTO approved_exports (
                    id, investigation_id, approved_at,
                    reviewer_label, artifact_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    artifact["export_id"],
                    investigation_id,
                    artifact["approved_at"],
                    label,
                    json.dumps(artifact, allow_nan=False),
                ),
            )
            return artifact
