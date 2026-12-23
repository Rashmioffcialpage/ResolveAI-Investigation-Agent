"""Evidence-driven demo workflow. No LLM or external actions."""

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from services.api.app.tools import (
    inspect_webhook_contract,
    read_delivery_logs,
    replay_webhook,
)


class Investigation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: str
    status: Literal["verified_in_simulator", "escalated"]
    summary: str
    evidence: list[dict] = Field(default_factory=list)
    trajectory: list[dict] = Field(default_factory=list)
    proposed_payload: dict | None = None
    external_action_taken: Literal[False] = False


def investigate(customer_id: str) -> Investigation:
    evidence = []
    trajectory = []

    def call(name, tool, *args):
        try:
            result = tool(customer_id, *args)
        except (ValueError, OSError) as error:
            trajectory.append({
                "tool": name,
                "outcome": "error",
                "error_type": type(error).__name__,
            })
            raise

        trajectory.append({"tool": name, "outcome": "success"})
        evidence.append({"tool": name, "result": result})
        return result

    def finish(status, summary, payload=None):
        return Investigation(
            customer_id=customer_id,
            status=status,
            summary=summary,
            evidence=evidence,
            trajectory=trajectory,
            proposed_payload=payload,
        )

    try:
        logs = call("read_delivery_logs", read_delivery_logs)
        contract = call("inspect_webhook_contract", inspect_webhook_contract)

        records = logs["records"]
        if not records:
            return finish("escalated", "No incident logs were available.")

        latest = max(records, key=lambda record: record["timestamp"])
        original = latest["request_body"]
        reproduced = call("replay_original", replay_webhook, original)

        if reproduced["http_status"] != 422:
            return finish(
                "escalated",
                "The supported schema-validation failure was not reproduced.",
            )

        schema = contract["request_schema"]
        errors = reproduced["response_body"].get("detail", [])
        missing_order_id = any(
            error.get("loc") == ["body", "order_id"]
            and error.get("type") == "missing"
            for error in errors
            if isinstance(error, dict)
        )

        # Explicit demo rule, not a general-purpose schema repair algorithm.
        supported = (
            "order_id" in schema.get("required", [])
            and "order_id" in schema.get("properties", {})
            and "orderId" not in schema.get("properties", {})
            and "orderId" in original
            and "order_id" not in original
            and missing_order_id
        )
        if not supported:
            return finish(
                "escalated",
                "Evidence did not support the demo field-renaming rule.",
            )

        proposed = dict(original)
        proposed["order_id"] = proposed.pop("orderId")
        verification = call("verify_proposal", replay_webhook, proposed)

        body = verification["response_body"]
        if (
            verification["http_status"] == 200
            and body.get("accepted") is True
            and body.get("order_id") == proposed["order_id"]
            and body.get("status") == proposed.get("status")
        ):
            return finish(
                "verified_in_simulator",
                "The API requires order_id. Renaming orderId to order_id "
                "resolved the reproduced failure in the local simulator.",
                proposed,
            )

        return finish(
            "escalated",
            "The proposed correction did not pass simulator verification.",
            proposed,
        )
    except (ValueError, OSError):
        return finish(
            "escalated",
            "An investigation tool failed; human review is required.",
        )


if __name__ == "__main__":
    print(investigate("demo-logistics").model_dump_json(indent=2))
