from __future__ import annotations

import re
from typing import Iterable

from fault_triage.models import TriageRecord

SAFETY_URGENT_CODES: frozenset[str] = frozenset(
    {
        "BRK_a001",
        "BRK_w003",
        "ABS_w002",
        "ESP_w003",
        "EPAS_a191",
        "EPAS_w202",
    }
)
_SAFETY_CODE_LOOKUP: dict[str, str] = {code.lower(): code for code in SAFETY_URGENT_CODES}

_CLAUSE_SPLIT_RE = re.compile(
    r"[.!?\n;]+|,|\b(?:but|however|though|although|except|yet)\b",
    re.IGNORECASE,
)

_NEGATION_PREFIX_RE = re.compile(
    r"\b(?:"
    r"no|not|never|without|none|neither|nor|hardly|scarcely|"
    r"free of|clear of|resolved|fixed|"
    r"no sign of|no signs of|no issue with|no issues with|"
    r"no problem with|no problems with|no evidence of|"
    r"don't|do not|doesn't|does not|didn't|did not|"
    r"isn't|is not|aren't|are not|wasn't|was not|weren't|were not|"
    r"haven't|have not|hasn't|has not|hadn't|had not"
    r")\b",
    re.IGNORECASE,
)

_REASSURANCE_SUFFIX_RE = re.compile(
    r"\b(?:"
    r"is fine|are fine|work fine|works fine|working fine|"
    r"working normally|is normal|are normal|no issue|no issues|"
    r"no problem|no problems|not an issue|all good|seems fine"
    r")\b",
    re.IGNORECASE,
)

# Positive-failure patterns where negative phrasing ("not working") IS the fault.
_SAFETY_POSITIVE_FAILURE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:brake|brakes|braking|abs)\b[^.?!;,\n]{0,40}\b"
            r"(?:not working|don't work|doesn't work|didn't work|won't stop|can't stop|cannot stop|failed|failing|lost|loss of)\b",
            re.IGNORECASE,
        ),
        "brake failure symptom",
    ),
    (
        re.compile(
            r"\b(?:can't|cannot|unable to|hard to|won't)\s+(?:brake|stop|steer|turn)\b",
            re.IGNORECASE,
        ),
        "brake or steering control failure",
    ),
    (
        re.compile(
            r"\b(?:steering|power steering|epas|stability|esp|esc|traction control)\b[^.?!;,\n]{0,40}\b"
            r"(?:not working|don't work|doesn't work|didn't work|failed|failing|locked|stuck|lost|loss of)\b",
            re.IGNORECASE,
        ),
        "steering or stability failure symptom",
    ),
    (
        re.compile(
            r"\bwipers?\b[^.?!;,\n]{0,40}\b"
            r"(?:fail|failing|failed|stuck|jammed|stopped|dead|not working|don't work|doesn't work|didn't work|won't move|won't wipe|froze|frozen)\b",
            re.IGNORECASE,
        ),
        "wipers failing or stuck",
    ),
)

# Standard safety symptoms (subject to negation check in the clause).
_SAFETY_SYMPTOM_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:brake|brakes|braking|brake pedal|abs)\b[^.?!;,\n]{0,45}\b"
            r"(?:soft|spongy|stiff|hard|grinding|squealing|scraping|pulling|fading|weak|low|leak|leaking|warning|light|alert|message|fault|issue|problem|noise|vibration|shudder|to the floor|sinks?)\b"
            r"|\b(?:soft|spongy|grinding|squealing|fading)\s+(?:brake|brakes|braking|brake pedal)\b"
            r"|\bbrake\s+(?:warning|light|alert|fault|failure|fluid leak)\b",
            re.IGNORECASE,
        ),
        "brake symptom or warning",
    ),
    (
        re.compile(
            r"\b(?:steering|power steering|steering wheel|epas)\b[^.?!;,\n]{0,45}\b"
            r"(?:heavy|stiff|hard|locked|lockup|loose|wandering|pulling|jerking|shaking|shudder|vibration|fault|warning|light|alert|assist|loss|noise|clunk)\b"
            r"|\b(?:heavy|stiff|locked|loose|pulling)\s+steering\b"
            r"|\bsteering\s+(?:warning|light|alert|fault|assist loss)\b",
            re.IGNORECASE,
        ),
        "steering symptom or warning",
    ),
    (
        re.compile(
            r"\b(?:stability|traction control|esp|esc)\b[^.?!;,\n]{0,45}\b"
            r"(?:warning|light|alert|fault|issue|problem|disabled|off|intervening|pulsing)\b"
            r"|\b(?:swerving|fishtailing|loss of control|skidding|skid)\b",
            re.IGNORECASE,
        ),
        "stability symptom or warning",
    ),
)

_BURNT_SMELL_RE = re.compile(
    r"\b(?:burnt|burning|charred|electrical)\s+(?:smell|odor|odour|scent)\b"
    r"|\bsmells?\s+(?:like\s+)?(?:burnt|burning)\b",
    re.IGNORECASE,
)
_SMOKE_RE = re.compile(r"\b(?:smoke|smoking|fumes)\b", re.IGNORECASE)
_PERSIST_RE = re.compile(
    r"\b(?:persists?|persisting|persistent|won't go away|doesn't go away|constant|continuous|still smells?|lingering|ongoing|every drive|all day|keeps? coming back)\b",
    re.IGNORECASE,
)

# Positive-failure patterns for soon symptoms.
_SOON_POSITIVE_FAILURE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:defrost|defroster|defogger)\b[^.?!;,\n]{0,40}\b"
            r"(?:fail|failing|failed|slow|weak|barely|takes forever|not working|don't work|doesn't work|won't clear|not clearing)\b",
            re.IGNORECASE,
        ),
        "failing or slow defrost",
    ),
    (
        re.compile(
            r"\b(?:rear|backup|reverse)\s+camera\b[^.?!;,\n]{0,40}\b"
            r"(?:frozen|freeze|freezing|stuck|black|blank|laggy|not updating|not working|doesn't work|won't load)\b",
            re.IGNORECASE,
        ),
        "frozen rear camera",
    ),
    (
        re.compile(
            r"\b(?:charge|charging)\s+(?:cable|plug|connector|port|handle)\b[^.?!;,\n]{0,40}\b"
            r"(?:stuck|jammed|locked|trapped|won't release|won't unplug|can't unplug|cannot unplug|can't remove)\b",
            re.IGNORECASE,
        ),
        "stuck charge cable",
    ),
    (
        re.compile(
            r"\b(?:charge|charging)\s+(?:fault|error|failure|warning)\b[^.?!;,\n]{0,50}\b"
            r"(?:stops? driving|won't drive|can't drive|cannot drive|unable to drive|prevents? driving|immobilized|won't shift|stranded)\b",
            re.IGNORECASE,
        ),
        "charge fault that stops driving",
    ),
)

_SOON_SYMPTOM_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:screen|display|center screen|infotainment|mcu)\b[^.?!;,\n]{0,45}\b"
            r"(?:reboot|reboots|rebooting|restart|restarts|restarting|resetting|crashing|blacking out)\b"
            r"[^.?!;,\n]{0,45}\b(?:while driving|during drive|mid-drive|on the highway|while moving|in motion)\b",
            re.IGNORECASE,
        ),
        "screen rebooting while driving",
    ),
    (
        re.compile(
            r"\b(?:streak|streaks|smear|smearing|haze)\b[^.?!;,\n]{0,45}\b"
            r"(?:blocking|obscuring|impairing|can't see|cannot see|view|visibility|windshield)\b",
            re.IGNORECASE,
        ),
        "streaks blocking view",
    ),
    (
        re.compile(
            r"\b(?:suspension|strut|struts|shock|shocks|air suspension|control arm|bushing)\b[^.?!;,\n]{0,45}\b"
            r"(?:noise|clunk|clunking|knock|knocking|squeak|squeaking|rattle|rattling|creak|creaking|groan|thud)\b"
            r"|\b(?:clunk|clunking|knocking)\s+(?:from|in)\s+(?:the\s+)?(?:front|rear\s+)?suspension\b",
            re.IGNORECASE,
        ),
        "suspension noise",
    ),
)

_ROUTINE_COMFORT_RE = re.compile(
    r"\b(?:"
    r"heated seat|seat heater|seat warmer|cooled seat|ventilated seat|seat massage|lumbar|headrest|"
    r"cupholder|cup holder|glovebox|glove box|vanity mirror|sun visor|"
    r"ambient light|ambient lighting|interior light|dome light|reading light|footwell light|"
    r"radio|bluetooth|speaker|speakers|audio|fm|am|usb port|wireless charger|phone charger|"
    r"floor mat|trim|cosmetic|paint|scratch|scuff|ding|dent|"
    r"console rattle|dash rattle|door panel rattle|wind noise|whistle|"
    r"washer fluid|wiper fluid|ac\b|a/c\b|air conditioning|climate|cabin temperature|fan noise|"
    r"liftgate|trunk|frunk|phone key|key fob|seatbelt chime|door handle|mirror fold"
    r")\b",
    re.IGNORECASE,
)

_CUTOFF_END_RE = re.compile(
    r"(?:\.\.\.|…|\[cut off\]|\[truncated\]|\(cut off\)|cut off|truncated)\s*$",
    re.IGNORECASE,
)
_DANGLING_END_RE = re.compile(
    r"\b(?:and|or|but|the|a|an|my|with|when|while|because|then|after|before|at|in|on|to|of|is|are|was|were|it)\s*$",
    re.IGNORECASE,
)
_UNCLEAR_MARKER_RE = re.compile(
    r"\b(?:unclear|illegible|garbled|unreadable|n/a)\b|\?\?\?",
    re.IGNORECASE,
)


def parse_codes(codes: str | Iterable[str] | None) -> list[str]:
    """Parse fault codes from a string or iterable into normalized tokens."""
    if codes is None:
        return []
    if isinstance(codes, str):
        tokens = re.split(r"[\s,;]+", codes.strip())
    else:
        tokens = [str(item).strip() for item in codes]
    return [tok for tok in tokens if tok]


def _split_clauses(text: str) -> list[str]:
    return [clause.strip() for clause in _CLAUSE_SPLIT_RE.split(text) if clause.strip()]


def _is_negated_in_clause(clause: str, match_start: int, match_end: int) -> bool:
    """Return True if a symptom match is negated or reassured within its clause."""
    prefix = clause[max(0, match_start - 50) : match_start]
    suffix = clause[match_end : match_end + 40]
    if _NEGATION_PREFIX_RE.search(prefix):
        return True
    if _REASSURANCE_SUFFIX_RE.search(suffix):
        return True
    return False


def _find_unnegated_match(
    clauses: list[str],
    patterns: tuple[tuple[re.Pattern[str], str], ...],
    *,
    check_negation: bool,
) -> str | None:
    for clause in clauses:
        for pattern, label in patterns:
            match = pattern.search(clause)
            if not match:
                continue
            if check_negation and _is_negated_in_clause(clause, match.start(), match.end()):
                continue
            return label
    return None


def _check_burnt_smell(clauses: list[str]) -> tuple[str | None, str | None]:
    """Return (safety_reason, soon_reason) for burnt smell / smoke / persistence."""
    has_burnt_smell = False
    has_smoke = False
    has_persist = False

    for clause in clauses:
        burnt_match = _BURNT_SMELL_RE.search(clause)
        if burnt_match and not _is_negated_in_clause(clause, burnt_match.start(), burnt_match.end()):
            has_burnt_smell = True

        smoke_match = _SMOKE_RE.search(clause)
        if smoke_match and not _is_negated_in_clause(clause, smoke_match.start(), smoke_match.end()):
            has_smoke = True

        persist_match = _PERSIST_RE.search(clause)
        if persist_match and not _is_negated_in_clause(clause, persist_match.start(), persist_match.end()):
            has_persist = True

    if has_burnt_smell and (has_smoke or has_persist):
        detail = "burnt smell with smoke" if has_smoke else "persisting burnt smell"
        return detail, None
    if has_burnt_smell:
        return None, "burnt smell without smoke or persistence"
    return None, None


def _is_cutoff_or_unclear(subject: str, text: str) -> bool:
    combined = f"{subject} {text}".strip()
    if len(combined) < 10 or len(combined.split()) < 3:
        return True
    if _UNCLEAR_MARKER_RE.search(combined):
        return True
    raw_text = text.strip() or subject.strip()
    if _CUTOFF_END_RE.search(raw_text) or _DANGLING_END_RE.search(raw_text):
        return True
    return False


def classify_fault(
    *,
    message_id: str,
    subject: str = "",
    text: str = "",
    codes: str | Iterable[str] | None = None,
) -> TriageRecord:
    """Classify a single overnight fault message into a validated TriageRecord.

    Note: hand_checked columns are never accepted or used for tag assignment.
    """
    parsed_codes = parse_codes(codes)
    matched_safety_codes = [
        _SAFETY_CODE_LOOKUP[c.lower()]
        for c in parsed_codes
        if c.lower() in _SAFETY_CODE_LOOKUP
    ]
    if matched_safety_codes:
        codes_str = ", ".join(dict.fromkeys(matched_safety_codes))
        return TriageRecord(
            message_id=message_id,
            tag="safety_urgent",
            fix_path="tow_and_inspect",
            reason=f"Safety-urgent fault code detected: {codes_str}",
            needs_review=False,
        )

    combined_parts = [part.strip() for part in (subject, text) if part and part.strip()]
    combined_text = ". ".join(combined_parts)
    clauses = _split_clauses(combined_text)

    # 1. Safety-urgent checks (highest match wins)
    safety_reason = _find_unnegated_match(
        clauses, _SAFETY_POSITIVE_FAILURE_PATTERNS, check_negation=False
    )
    if safety_reason is None:
        safety_reason = _find_unnegated_match(
            clauses, _SAFETY_SYMPTOM_PATTERNS, check_negation=True
        )
    burnt_safety, burnt_soon = _check_burnt_smell(clauses)
    if safety_reason is None:
        safety_reason = burnt_safety

    if safety_reason is not None:
        return TriageRecord(
            message_id=message_id,
            tag="safety_urgent",
            fix_path="tow_and_inspect",
            reason=f"Safety-urgent symptom: {safety_reason}",
            needs_review=False,
        )

    # 2. Soon checks
    soon_reason = _find_unnegated_match(
        clauses, _SOON_POSITIVE_FAILURE_PATTERNS, check_negation=False
    )
    if soon_reason is None:
        soon_reason = _find_unnegated_match(
            clauses, _SOON_SYMPTOM_PATTERNS, check_negation=True
        )
    if soon_reason is None:
        soon_reason = burnt_soon

    if soon_reason is not None:
        return TriageRecord(
            message_id=message_id,
            tag="soon",
            fix_path="early_inspection",
            reason=f"Soon inspection symptom: {soon_reason}",
            needs_review=False,
        )

    # 3. Cut-off or unclear with no safety symptom -> soon, human_review, needs_review=True
    if _is_cutoff_or_unclear(subject, text):
        return TriageRecord(
            message_id=message_id,
            tag="soon",
            fix_path="human_review",
            reason="Message is cut off or unclear with no clear safety symptom",
            needs_review=True,
        )

    # 4. Routine: only clear comfort or convenience issues
    routine_match = _find_unnegated_match(
        clauses,
        ((_ROUTINE_COMFORT_RE, "clear comfort or convenience issue"),),
        check_negation=True,
    )
    if routine_match is not None:
        return TriageRecord(
            message_id=message_id,
            tag="routine",
            fix_path="next_slot",
            reason=f"Routine: {routine_match}",
            needs_review=False,
        )

    # Fallback when no clear comfort/convenience issue is identified -> human review
    return TriageRecord(
        message_id=message_id,
        tag="soon",
        fix_path="human_review",
        reason="Unclear fault description with no clear safety or comfort-only symptom",
        needs_review=True,
    )
