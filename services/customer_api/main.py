"""Local customer-system simulator. Uses synthetic data only."""

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(
    title="ResolveAI Customer Simulator",
    version="0.1.0",
)


class DeliveryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    order_id: str = Field(min_length=1, max_length=64)
    status: str = Field(pattern=r"^(shipped|delivered|delayed)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhooks/delivery")
def delivery_webhook(event: DeliveryEvent):
    return {
        "accepted": True,
        "order_id": event.order_id,
        "status": event.status,
    }
