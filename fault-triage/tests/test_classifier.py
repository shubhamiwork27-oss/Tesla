import pytest

from fault_triage.classifier import SAFETY_URGENT_CODES, classify_fault


@pytest.mark.parametrize("code", sorted(SAFETY_URGENT_CODES))
def test_safety_urgent_codes_force_safety_urgent(code: str) -> None:
    record = classify_fault(
        message_id="MSG-1",
        subject="Minor question",
        text="Cupholder feels a bit loose, no rush at all.",
        codes=code,
    )
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"
    assert record.needs_review is False


@pytest.mark.parametrize("codes", ["NONE", "HVAC_001", "INF_120"])
def test_none_or_other_codes_never_lower_priority(codes: str) -> None:
    record = classify_fault(
        message_id="MSG-2",
        subject="Brake pedal soft",
        text="Brakes feel spongy when stopping at lights.",
        codes=codes,
    )
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"


@pytest.mark.parametrize(
    ("subject", "text"),
    [
        ("Brake warning", "Red brake warning light came on this morning."),
        ("Steering issue", "Steering wheel became very heavy and hard to turn."),
        ("Stability alert", "ESP warning light flashing and car swerving."),
        ("Wipers stuck", "Windshield wipers stopped working in heavy rain."),
        ("Smoke", "Burnt smell with smoke coming from under the hood."),
        ("Smell", "Strong burnt smell that persists on every drive."),
    ],
)
def test_safety_urgent_symptoms(subject: str, text: str) -> None:
    record = classify_fault(message_id="MSG-3", subject=subject, text=text, codes="NONE")
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"


@pytest.mark.parametrize(
    ("subject", "text"),
    [
        ("Defrost", "Windshield defrost is very slow and barely clearing fog."),
        ("Camera", "Rear camera is frozen when reversing."),
        ("Odor", "Brief burnt smell earlier, no smoke and it went away."),
        ("Screen", "Center screen keeps rebooting while driving on the highway."),
        ("Wipers", "Streaks blocking view on the windshield."),
        ("Noise", "Loud suspension clunking noise over bumps."),
        ("Charging", "Charge cable is stuck in the port and won't release."),
        ("Charge fault", "Charging fault error that stops driving and won't shift."),
    ],
)
def test_soon_symptoms(subject: str, text: str) -> None:
    record = classify_fault(message_id="MSG-4", subject=subject, text=text, codes="NONE")
    assert record.tag == "soon"
    assert record.fix_path == "early_inspection"
    assert record.needs_review is False


def test_routine_comfort_issue() -> None:
    record = classify_fault(
        message_id="MSG-5",
        subject="Seat heater",
        text="Driver heated seat is not warming up as much as usual.",
        codes="NONE",
    )
    assert record.tag == "routine"
    assert record.fix_path == "next_slot"
    assert record.needs_review is False


def test_highest_match_wins() -> None:
    record = classify_fault(
        message_id="MSG-6",
        subject="Multiple things",
        text="Heated seat is warm, suspension clunking noise, and brakes are grinding.",
        codes="NONE",
    )
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"


def test_handles_negations() -> None:
    record = classify_fault(
        message_id="MSG-7",
        subject="Comfort check",
        text="No brake issue, steering is fine, no smoke. Heated seat is not warming.",
        codes="NONE",
    )
    assert record.tag == "routine"
    assert record.fix_path == "next_slot"


def test_negation_only_applies_to_its_clause() -> None:
    record = classify_fault(
        message_id="MSG-8",
        subject="Update",
        text="No brake issue, however wipers are stuck and won't move.",
        codes="NONE",
    )
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"


def test_ignores_owner_tone() -> None:
    urgent_tone_routine = classify_fault(
        message_id="MSG-9",
        subject="EMERGENCY ASAP FIX NOW!!!",
        text="My cupholder is loose, this is totally unacceptable!",
        codes="NONE",
    )
    assert urgent_tone_routine.tag == "routine"
    assert urgent_tone_routine.fix_path == "next_slot"

    calm_tone_safety = classify_fault(
        message_id="MSG-10",
        subject="Whenever you have time",
        text="No rush at all, just noticed the brake pedal goes to the floor sometimes.",
        codes="NONE",
    )
    assert calm_tone_safety.tag == "safety_urgent"
    assert calm_tone_safety.fix_path == "tow_and_inspect"


def test_cutoff_or_unclear_with_no_safety_symptom() -> None:
    record = classify_fault(
        message_id="MSG-11",
        subject="Issue",
        text="Car started making a weird thing when...",
        codes="NONE",
    )
    assert record.tag == "soon"
    assert record.fix_path == "human_review"
    assert record.needs_review is True


def test_reads_subject_and_text() -> None:
    record = classify_fault(
        message_id="MSG-12",
        subject="Power steering assist loss",
        text="Happened this morning on the way to work.",
        codes="NONE",
    )
    assert record.tag == "safety_urgent"
    assert record.fix_path == "tow_and_inspect"
