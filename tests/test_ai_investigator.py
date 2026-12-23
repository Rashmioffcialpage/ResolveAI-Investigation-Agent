from services.api.app import ai_investigator as workflow
from services.api.app.llm import ProposalGenerationError
from services.api.app.proposal import Proposal


def rename(target="order_id"):
    return Proposal(
        decision="rename_field",
        explanation="The contract and replay support this rename.",
        source_field="orderId",
        target_field=target,
    )


def test_ai_proposal_must_pass_validation_and_replay(monkeypatch):
    monkeypatch.setattr(
        workflow, "generate_proposal",
        lambda evidence: (rename(), {"model": "mock-provider"}),
    )

    result = workflow.investigate_ai("demo-logistics")

    assert result.status == "verified_in_simulator"
    assert result.external_action_taken is False
    assert [step["tool"] for step in result.trajectory] == [
        "read_delivery_logs",
        "inspect_webhook_contract",
        "replay_original",
        "generate_proposal",
        "validate_proposal",
        "verify_proposal",
    ]


def test_invalid_model_proposal_is_not_replayed(monkeypatch):
    monkeypatch.setattr(
        workflow, "generate_proposal",
        lambda evidence: (rename("invented_field"), {}),
    )

    result = workflow.investigate_ai("demo-logistics")

    assert result.status == "escalated"
    assert result.proposed_payload is None
    assert not any(
        step["tool"] == "verify_proposal"
        for step in result.trajectory
    )


def test_provider_failure_escalates_without_claiming_success(monkeypatch):
    def unavailable(evidence):
        raise ProposalGenerationError("Provider unavailable")

    monkeypatch.setattr(workflow, "generate_proposal", unavailable)

    result = workflow.investigate_ai("demo-logistics")

    assert result.status == "escalated"
    assert result.proposal is None
    assert result.external_action_taken is False
    assert result.trajectory[-1] == {
        "tool": "generate_proposal",
        "outcome": "error",
    }
