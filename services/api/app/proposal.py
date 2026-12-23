"""Validate a model proposal before simulator verification."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: Literal["rename_field", "escalate"]
    explanation: str = Field(min_length=1, max_length=1500)
    source_field: str | None = Field(default=None, max_length=64)
    target_field: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def check_decision(self):
        if self.decision == "rename_field":
            if not self.source_field or not self.target_field:
                raise ValueError("A rename requires source and target fields.")
            if self.source_field == self.target_field:
                raise ValueError("Source and target must differ.")
        elif self.source_field is not None or self.target_field is not None:
            raise ValueError("An escalation cannot contain a field rename.")
        return self


def construct_candidate(
    proposal: Proposal,
    original: dict,
    request_schema: dict,
) -> dict:
    if proposal.decision != "rename_field":
        raise ValueError("Escalated proposals cannot be replayed.")

    source = proposal.source_field
    target = proposal.target_field
    properties = request_schema.get("properties", {})

    if source not in original:
        raise ValueError("Source field is absent.")
    if source in properties:
        raise ValueError("Cannot rename a field already defined by the contract.")
    if target in original:
        raise ValueError("Cannot overwrite an existing field.")
    if target not in properties:
        raise ValueError("Target field is not defined by the contract.")
    if target not in request_schema.get("required", []):
        raise ValueError("Demo repairs only missing required fields.")

    candidate = dict(original)
    candidate[target] = candidate.pop(source)
    return candidate
