from services.api.app import investigator


def test_supported_correction_is_verified():
    result = investigator.investigate("demo-logistics")

    assert result.status == "verified_in_simulator"
    assert result.proposed_payload == {
        "order_id": "ORD-1001",
        "status": "delivered",
    }
    assert [step["tool"] for step in result.trajectory] == [
        "read_delivery_logs",
        "inspect_webhook_contract",
        "replay_original",
        "verify_proposal",
    ]
    assert result.external_action_taken is False


def test_missing_logs_escalate_without_replaying(monkeypatch):
    monkeypatch.setattr(
        investigator,
        "read_delivery_logs",
        lambda customer: {"records": []},
    )

    result = investigator.investigate("demo-logistics")

    assert result.status == "escalated"
    assert result.proposed_payload is None
    assert not any(
        step["tool"].startswith("replay")
        for step in result.trajectory
    )


def test_failed_verification_does_not_claim_success(monkeypatch):
    real_replay = investigator.replay_webhook

    def replay(customer, payload):
        if "order_id" in payload:
            return {
                "http_status": 503,
                "response_body": {"detail": "Simulator unavailable"},
            }
        return real_replay(customer, payload)

    monkeypatch.setattr(investigator, "replay_webhook", replay)

    result = investigator.investigate("demo-logistics")

    assert result.status == "escalated"
    assert result.external_action_taken is False


def test_tool_failure_produces_a_structured_escalation(monkeypatch):
    def unavailable(customer):
        raise OSError("Fixture unavailable")

    monkeypatch.setattr(
        investigator, "read_delivery_logs", unavailable
    )

    result = investigator.investigate("demo-logistics")

    assert result.status == "escalated"
    assert result.trajectory[0]["outcome"] == "error"
    assert result.proposed_payload is None
