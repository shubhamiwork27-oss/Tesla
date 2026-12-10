from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

Tag = Literal["safety_urgent", "soon", "routine"]
FixPath = Literal["tow_and_inspect", "early_inspection", "next_slot", "human_review"]

ALLOWED_TAG_FIX_PAIRS: dict[Tag, set[FixPath]] = {
    "safety_urgent": {"tow_and_inspect"},
    "soon": {"early_inspection", "human_review"},
    "routine": {"next_slot"},
}

TAG_PRIORITY: dict[Tag, int] = {
    "safety_urgent": 0,
    "soon": 1,
    "routine": 2,
}

FIX_PATH_MEANINGS: dict[FixPath, str] = {
    "tow_and_inspect": "call now, advise not to drive, tow, inspect",
    "early_inspection": "call within one working day, say when to stop driving",
    "next_slot": "next convenient visit",
    "human_review": "a person calls the owner, then decides",
}


class TriageRecord(BaseModel):
    """Validated output record for a single triaged fault message."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    tag: Tag
    fix_path: FixPath
    reason: str
    needs_review: bool

    @field_validator("message_id", "reason")
    @classmethod
    def _reject_empty_strings(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Field must be a non-empty string")
        return value.strip()

    @model_validator(mode="after")
    def _validate_tag_fix_pair(self) -> TriageRecord:
        allowed = ALLOWED_TAG_FIX_PAIRS[self.tag]
        if self.fix_path not in allowed:
            allowed_str = ", ".join(sorted(allowed))
            raise ValueError(
                f"Mismatched tag/fix_path pair: tag={self.tag!r} requires "
                f"fix_path in {{{allowed_str}}}, got {self.fix_path!r}"
            )
        return self
