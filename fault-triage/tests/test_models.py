import pytest
from pydantic import ValidationError

from fault_triage.models import TriageRecord


@pytest.mark.parametrize(
    ("tag", "fix_path"),
    [
        ("safety_urgent", "tow_and_inspect"),
        ("soon", "early_inspection"),
        ("soon", "human_review"),
        ("routine", "next_slot"),
    ],
)
def test_valid_tag_fix_path_pairs(tag: str, fix_path: str) -> None:
    record = TriageRecord(
        message_id="MSG-10001",
        tag=tag,
        fix_path=fix_path,
        reason="Valid reason",
        needs_review=False,
    )
    assert record.tag == tag
    assert record.fix_path == fix_path


@pytest.mark.parametrize(
    ("tag", "fix_path"),
    [
        ("safety_urgent", "early_inspection"),
        ("safety_urgent", "next_slot"),
        ("safety_urgent", "human_review"),
        ("soon", "tow_and_inspect"),
        ("soon", "next_slot"),
        ("routine", "tow_and_inspect"),
        ("routine", "early_inspection"),
        ("routine", "human_review"),
    ],
)
def test_mismatched_tag_fix_path_pairs_fail(tag: str, fix_path: str) -> None:
    with pytest.raises(ValidationError):
        TriageRecord(
            message_id="MSG-10002",
            tag=tag,
            fix_path=fix_path,
            reason="Mismatched pair",
            needs_review=False,
        )


def test_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        TriageRecord(
            message_id="MSG-10003",
            tag="routine",
            fix_path="next_slot",
            reason="Heated seat issue",
            needs_review=False,
            extra_field="not allowed",
        )


@pytest.mark.parametrize("field", ["message_id", "reason"])
@pytest.mark.parametrize("bad_value", ["", "   ", "\t\n"])
def test_rejects_empty_strings(field: str, bad_value: str) -> None:
    payload = {
        "message_id": "MSG-10004",
        "tag": "routine",
        "fix_path": "next_slot",
        "reason": "Heated seat issue",
        "needs_review": False,
    }
    payload[field] = bad_value
    with pytest.raises(ValidationError):
        TriageRecord(**payload)


@pytest.mark.parametrize(
    "missing_field",
    ["message_id", "tag", "fix_path", "reason", "needs_review"],
)
def test_rejects_missing_required_fields(missing_field: str) -> None:
    payload = {
        "message_id": "MSG-10005",
        "tag": "routine",
        "fix_path": "next_slot",
        "reason": "Heated seat issue",
        "needs_review": False,
    }
    del payload[missing_field]
    with pytest.raises(ValidationError):
        TriageRecord(**payload)


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("tag", "urgent"),
        ("tag", None),
        ("fix_path", "call_later"),
        ("fix_path", None),
        ("needs_review", None),
        ("needs_review", "maybe"),
        ("needs_review", 2),
        ("message_id", None),
        ("reason", None),
    ],
)
def test_rejects_bad_values(field: str, bad_value: object) -> None:
    payload: dict[str, object] = {
        "message_id": "MSG-10006",
        "tag": "routine",
        "fix_path": "next_slot",
        "reason": "Heated seat issue",
        "needs_review": False,
    }
    payload[field] = bad_value
    with pytest.raises(ValidationError):
        TriageRecord(**payload)
