import json
from types import SimpleNamespace

import pytest

from services.api.app import llm

VALID = {
    "decision": "rename_field",
    "explanation": "The contract requires order_id; replay reports it missing.",
    "source_field": "orderId",
    "target_field": "order_id",
}


def test_valid_structured_proposal_is_parsed():
    result = llm.parse_proposal(json.dumps(VALID))
    assert result.source_field == "orderId"
    assert result.target_field == "order_id"


@pytest.mark.parametrize("text", [
    None,
    "not JSON",
    json.dumps({**VALID, "payload": {"order_id": "CHANGED"}}),
])
def test_invalid_model_output_is_rejected(text):
    with pytest.raises(llm.ProposalGenerationError):
        llm.parse_proposal(text)


def test_generator_uses_schema_and_returns_usage(monkeypatch):
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                candidates=[SimpleNamespace(finish_reason="STOP")],
                text=json.dumps(VALID),
                usage_metadata=SimpleNamespace(
                    prompt_token_count=100,
                    candidates_token_count=50,
                    total_token_count=150,
                ),
            )

    monkeypatch.setattr(llm.genai, "Client", FakeClient)
    monkeypatch.setattr(
        llm, "dotenv_values",
        lambda path: {
            "GEMINI_API_KEY": "test-key",
            "GEMINI_MODEL": "test-model",
        },
    )

    proposal, usage = llm.generate_proposal(
        [{"tool": "example", "result": {"http_status": 422}}]
    )

    assert proposal.decision == "rename_field"
    assert usage["total_tokens"] == 150
    assert len(calls) == 1
    assert calls[0]["config"].response_json_schema["additionalProperties"] is False
    assert '"http_status": 422' in calls[0]["contents"]
