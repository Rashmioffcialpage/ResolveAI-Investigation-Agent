"""Investigation tools scoped to the local synthetic customer system."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from services.customer_api.main import app

ROOT = Path(__file__).resolve().parents[3]
CUSTOMER = "demo-logistics"
WEBHOOK_PATH = "/webhooks/delivery"


def require_customer(customer_id: str):
    if customer_id != CUSTOMER:
        raise ValueError("Unknown demo customer.")


def read_delivery_logs(customer_id: str) -> dict:
    require_customer(customer_id)
    records = json.loads(
        (ROOT / "fixtures/delivery_logs.json").read_text()
    )
    return {
        "source": "synthetic_delivery_logs",
        "customer_id": customer_id,
        "records": [
            record for record in records
            if record["customer_id"] == customer_id
        ],
    }


def inspect_webhook_contract(customer_id: str) -> dict:
    require_customer(customer_id)
    specification = app.openapi()
    operation = specification["paths"][WEBHOOK_PATH]["post"]
    schema = operation["requestBody"]["content"]["application/json"]["schema"]

    if "$ref" in schema:
        prefix = "#/components/schemas/"
        reference = schema["$ref"]
        if not reference.startswith(prefix):
            raise ValueError("Unsupported schema reference.")
        schema = specification["components"]["schemas"][
            reference.removeprefix(prefix)
        ]

    return {
        "source": "customer_simulator_openapi",
        "method": "POST",
        "path": WEBHOOK_PATH,
        "request_schema": schema,
    }


def replay_webhook(customer_id: str, payload: dict) -> dict:
    require_customer(customer_id)

    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")
    encoded = json.dumps(payload, allow_nan=False).encode()
    if len(encoded) > 16_384:
        raise ValueError("Replay payload exceeds 16 KB.")

    # Fixed in-process destination: no external URL or customer action.
    with TestClient(app) as client:
        response = client.post(WEBHOOK_PATH, json=payload)

    return {
        "source": "local_simulator_replay",
        "method": "POST",
        "path": WEBHOOK_PATH,
        "http_status": response.status_code,
        "response_body": response.json(),
        "external_request_made": False,
    }
