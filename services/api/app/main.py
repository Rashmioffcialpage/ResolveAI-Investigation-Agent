"""ResolveAI API — local synthetic demo with saved investigations."""

import sqlite3
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from services.api.app import history
from services.api.app.ai_investigator import AIInvestigation, investigate_ai
from services.api.app.investigator import Investigation, investigate

app = FastAPI(title="ResolveAI", version="0.1.0")


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    customer_id: Literal["demo-logistics"]


class SavedInvestigation(Investigation):
    investigation_id: str


class SavedAIInvestigation(AIInvestigation):
    investigation_id: str


def persist(result, mode):
    try:
        return history.save_investigation(
            result.model_dump(mode="json"), mode
        )
    except (sqlite3.Error, OSError):
        raise HTTPException(
            503,
            "Investigation completed, but saving failed. "
            "Do not automatically repeat a Gemini request.",
        ) from None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "deterministic_demo"}


@app.post("/investigations", response_model=SavedInvestigation)
def create_investigation(body: InvestigationRequest):
    result = investigate(body.customer_id)
    saved_id = persist(result, "deterministic")
    return SavedInvestigation(
        **result.model_dump(), investigation_id=saved_id
    )


@app.post("/investigations/ai", response_model=SavedAIInvestigation)
def create_ai_investigation(body: InvestigationRequest):
    result = investigate_ai(body.customer_id)
    saved_id = persist(result, "gemini")
    return SavedAIInvestigation(
        **result.model_dump(), investigation_id=saved_id
    )


@app.get("/history")
def list_history(limit: int = Query(default=20, ge=1, le=100)):
    try:
        return {"investigations": history.list_investigations(limit)}
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "History storage is unavailable.") from None


@app.get("/history/{investigation_id}")
def read_history(investigation_id: UUID):
    try:
        saved = history.get_investigation(str(investigation_id))
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "History storage is unavailable.") from None

    if saved is None:
        raise HTTPException(404, "Investigation not found.")
    return saved


from pydantic import Field
from services.api.app.exports import approve_export


class ExportApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    approved: bool
    reviewer_label: str = Field(min_length=1, max_length=100)


@app.post("/history/{investigation_id}/approve-export")
def approve_proposal_export(
    investigation_id: UUID,
    body: ExportApprovalRequest,
):
    if not body.approved:
        raise HTTPException(400, "Explicit export approval is required.")

    try:
        return approve_export(
            str(investigation_id),
            body.reviewer_label,
        )
    except LookupError:
        raise HTTPException(404, "Investigation not found.") from None
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "Approval storage is unavailable.") from None
