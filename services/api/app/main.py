"""ResolveAI investigation API — local synthetic demo."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict

from services.api.app.investigator import Investigation, investigate

app = FastAPI(title="ResolveAI", version="0.1.0")


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    customer_id: Literal["demo-logistics"]


@app.get("/health")
def health():
    return {"status": "ok", "mode": "deterministic_demo"}


@app.post("/investigations", response_model=Investigation)
def create_investigation(body: InvestigationRequest):
    return investigate(body.customer_id)


from services.api.app.ai_investigator import AIInvestigation, investigate_ai


@app.post("/investigations/ai", response_model=AIInvestigation)
def create_ai_investigation(body: InvestigationRequest):
    return investigate_ai(body.customer_id)
