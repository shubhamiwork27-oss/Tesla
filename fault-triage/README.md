# fault-triage

Triage overnight vehicle fault CSV reports with strict Pydantic validation, deterministic rule-based classification, priority-sorted CSV output, and explicit reporting of rejected rows.

## Setup

```powershell
cd d:\Code\zero\Tesla\fault-triage
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Run

```powershell
fault-triage path\to\overnight_faults.csv -o path\to\triaged_faults.csv
```

Or via module execution:

```powershell
python -m fault_triage path\to\overnight_faults.csv -o path\to\triaged_faults.csv
```

If `-o` / `--output` is omitted, the output is written alongside the input as `<input>_triaged.csv`. Rejected rows are never dropped silently; they are printed to `stderr` with row number, `message_id`, and validation error.

> [!NOTE]
> Customer data (`*.csv`, `data/`, `output/`) is excluded via `.gitignore` and must never be committed to git.

## Run Tests

```powershell
pytest
```

## Key prompt

> Create a new Python repo, fault-triage, that triages the overnight
> fault CSV (I will give you its path).
>
> MODEL
> Use a Pydantic model for each output record: message_id, tag,
> fix_path, reason, needs_review (bool). All fields are required.
> Reject extra fields and empty strings.
> tag: only safety_urgent, soon, routine.
> fix_path: only tow_and_inspect, early_inspection, next_slot,
> human_review.
> Reject mismatched pairs:
> - safety_urgent -> tow_and_inspect
> - soon -> early_inspection or human_review
> - routine -> next_slot
>
> TAGGING (highest match wins)
> - safety_urgent: any brake, steering or stability symptom or warning;
>   wipers failing or stuck; burnt smell that persists or has smoke
> - soon: failing or slow defrost, frozen rear camera, burnt smell,
>   screen rebooting while driving, streaks blocking view, suspension
>   noise, stuck charge cable, charge fault that stops driving
> - routine: only clear comfort or convenience issues
> Codes BRK_a001, BRK_w003, ABS_w002, ESP_w003, EPAS_a191, EPAS_w202
> force safety_urgent. NONE or other codes never lower priority.
> Read subject and text. Handle negations. Ignore the owner's tone.
> Cut-off or unclear with no safety symptom: soon, human_review,
> needs_review=true.
>
> FIX PATH MEANINGS
> tow_and_inspect: call now, advise not to drive, tow, inspect
> early_inspection: call within one working day, say when to stop driving
> next_slot: next convenient visit
> human_review: a person calls the owner, then decides
>
> TESTS
> Never use hand_checked columns to assign tags. Every
> hand_checked_safety_fault=True row must be safety_urgent. False on an
> unchecked row does not mean safe. MSG-10018 and 10198 are
> safety_urgent; 10035 is routine. Test that bad or missing values fail.
>
> OUTPUT AND README
> Write a CSV sorted by priority. Report rejected rows; never drop them
> silently. Keep customer data out of git.
> In README.md, add run steps and a "Key prompt" note containing this
> whole prompt.
