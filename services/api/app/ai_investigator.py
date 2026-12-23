"""LLM-assisted diagnosis with application-controlled verification."""

from typing import Literal

from pydantic import Field

from services.api.app.investigator import Investigation
from services.api.app.llm import ProposalGenerationError, generate_proposal
from services.api.app.proposal import Proposal, construct_candidate
from services.api.app.tools import (
    inspect_webhook_contract,
    read_delivery_logs,
    replay_webhook,
)


class AIInvestigation(Investigation):
    mode: Literal["gemini"] = "gemini"
    proposal: Proposal | None = None
    usage: dict = Field(default_factory=dict)


def investigate_ai(customer_id: str) -> AIInvestigation:
    result = AIInvestigation(
        customer_id=customer_id,
        status="escalated",
        summary="Investigation requires human review.",
    )

    def call(name, tool, *args):
        try:
            output = tool(customer_id, *args)
        except (ValueError, OSError):
            result.trajectory.append({"tool": name, "outcome": "error"})
            raise
        result.trajectory.append({"tool": name, "outcome": "success"})
        result.evidence.append({"tool": name, "result": output})
        return output

    try:
        logs = call("read_delivery_logs", read_delivery_logs)
        contract = call("inspect_webhook_contract", inspect_webhook_contract)

        if not logs["records"]:
            result.summary = "No incident logs were available."
            return result

        latest = max(logs["records"], key=lambda row: row["timestamp"])
        original = latest["request_body"]
        reproduced = call("replay_original", replay_webhook, original)

        if reproduced["http_status"] != 422:
            result.summary = "The supported validation failure was not reproduced."
            return result

        try:
            proposal, usage = generate_proposal(result.evidence)
        except ProposalGenerationError:
            result.trajectory.append({
                "tool": "generate_proposal", "outcome": "error",
            })
            raise

        result.proposal = proposal
        result.usage = usage
        result.trajectory.append({
            "tool": "generate_proposal", "outcome": "success",
        })

        if proposal.decision == "escalate":
            result.summary = "The model requested human review; no repair was tested."
            return result

        try:
            candidate = construct_candidate(
                proposal, original, contract["request_schema"]
            )
        except ValueError:
            result.trajectory.append({
                "tool": "validate_proposal", "outcome": "error",
            })
            result.summary = "Application validation rejected the model proposal."
            return result

        result.trajectory.append({
            "tool": "validate_proposal", "outcome": "success",
        })
        result.proposed_payload = candidate
        verified = call("verify_proposal", replay_webhook, candidate)
        body = verified["response_body"]

        if (
            verified["http_status"] == 200
            and body.get("accepted") is True
            and body.get("order_id") == candidate.get("order_id")
            and body.get("status") == candidate.get("status")
        ):
            result.status = "verified_in_simulator"
            result.summary = (
                "The model-proposed field rename passed application validation "
                "and resolved the reproduced failure in the local simulator."
            )
        else:
            result.summary = "The proposed repair failed simulator verification."

        return result

    except (ProposalGenerationError, ValueError, OSError):
        result.summary = (
            "An investigation step failed. Human review is required; "
            "no external action was taken."
        )
        return result
