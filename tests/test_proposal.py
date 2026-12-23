import pytest

from services.api.app.proposal import Proposal, construct_candidate

SCHEMA = {
    "properties": {"order_id": {}, "status": {}},
    "required": ["order_id", "status"],
}


def proposal(**overrides):
    return Proposal.model_validate({
        "decision": "rename_field",
        "explanation": "The contract requires order_id.",
        "source_field": "orderId",
        "target_field": "order_id",
        **overrides,
    })


def test_candidate_preserves_values_and_original():
    original = {"orderId": "ORD-1001", "status": "delivered"}
    candidate = construct_candidate(proposal(), original, SCHEMA)

    assert candidate == {
        "order_id": "ORD-1001",
        "status": "delivered",
    }
    assert original == {
        "orderId": "ORD-1001",
        "status": "delivered",
    }


def test_existing_target_cannot_be_overwritten():
    with pytest.raises(ValueError, match="overwrite"):
        construct_candidate(
            proposal(),
            {"orderId": "ORD-1001", "order_id": "ORD-9999"},
            SCHEMA,
        )


def test_invented_contract_field_is_rejected():
    with pytest.raises(ValueError, match="not defined"):
        construct_candidate(
            proposal(target_field="account_id"),
            {"orderId": "ORD-1001"},
            SCHEMA,
        )


def test_model_cannot_supply_arbitrary_payload():
    with pytest.raises(ValueError):
        proposal(payload={"order_id": "CHANGED"})


def test_escalation_cannot_be_replayed():
    escalation = Proposal(
        decision="escalate",
        explanation="Evidence is insufficient.",
    )
    with pytest.raises(ValueError, match="cannot be replayed"):
        construct_candidate(escalation, {}, SCHEMA)


def test_contract_defined_source_cannot_be_renamed():
    with pytest.raises(ValueError, match="already defined"):
        construct_candidate(
            proposal(source_field="status"),
            {"status": "delivered"},
            SCHEMA,
        )
