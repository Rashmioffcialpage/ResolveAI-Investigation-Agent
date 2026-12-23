import pytest

from services.api.app.tools import (
    inspect_webhook_contract,
    read_delivery_logs,
    replay_webhook,
)

CUSTOMER = "demo-logistics"


def test_contract_exposes_required_field():
    contract = inspect_webhook_contract(CUSTOMER)
    schema = contract["request_schema"]

    assert "order_id" in schema["required"]
    assert "orderId" not in schema["properties"]
    assert schema["additionalProperties"] is False


def test_logged_failure_and_proposed_fix_can_be_verified():
    logs = read_delivery_logs(CUSTOMER)
    original = logs["records"][0]["request_body"]
    original_copy = dict(original)

    failed = replay_webhook(CUSTOMER, original)
    assert failed["http_status"] == 422

    corrected = dict(original)
    corrected["order_id"] = corrected.pop("orderId")
    verified = replay_webhook(CUSTOMER, corrected)

    assert verified["http_status"] == 200
    assert verified["response_body"]["accepted"] is True
    assert original == original_copy


@pytest.mark.parametrize(
    "tool",
    [read_delivery_logs, inspect_webhook_contract, replay_webhook],
)
def test_unknown_customer_is_rejected(tool):
    with pytest.raises(ValueError, match="Unknown demo customer"):
        if tool is replay_webhook:
            tool("another-customer", {})
        else:
            tool("another-customer")


def test_oversized_replay_is_rejected():
    with pytest.raises(ValueError, match="16 KB"):
        replay_webhook(CUSTOMER, {"value": "x" * 20_000})
