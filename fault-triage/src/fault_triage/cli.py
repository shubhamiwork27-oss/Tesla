from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from fault_triage.classifier import classify_fault
from fault_triage.models import TAG_PRIORITY, TriageRecord

OUTPUT_FIELDNAMES = ["message_id", "tag", "fix_path", "reason", "needs_review"]


@dataclass(frozen=True)
class RejectedRow:
    """Details about an input CSV row that failed validation."""

    row_number: int
    message_id: str
    error: str


@dataclass(frozen=True)
class TriageSummary:
    """Result of triaging an input CSV file."""

    records: list[TriageRecord]
    rejected: list[RejectedRow]
    output_path: Path


def _pick_field(row: dict[str, str], candidates: tuple[str, ...]) -> str:
    lowered = {k.strip().lower(): (v or "") for k, v in row.items() if k is not None}
    for name in candidates:
        if name in lowered:
            return lowered[name]
    return ""


def triage_csv(
    input_path: Path | str,
    output_path: Path | str | None = None,
) -> TriageSummary:
    """Read an overnight fault CSV, validate & triage rows, sort by priority, and write output CSV.

    Never uses hand_checked columns to assign tags.
    Never drops invalid rows silently: rejected rows are returned and printed to stderr.
    """
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Input CSV not found: {src}")

    dst = Path(output_path) if output_path is not None else src.with_name(f"{src.stem}_triaged.csv")

    records: list[TriageRecord] = []
    rejected: list[RejectedRow] = []

    with src.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"Input CSV has no header row: {src}")

        for idx, row in enumerate(reader, start=2):
            message_id = _pick_field(row, ("message_id", "msg_id", "id"))
            subject = _pick_field(row, ("subject", "title"))
            text = _pick_field(row, ("text", "body", "message", "description"))
            codes = _pick_field(row, ("codes", "code", "fault_code", "fault_codes", "dtc"))

            try:
                record = classify_fault(
                    message_id=message_id,
                    subject=subject,
                    text=text,
                    codes=codes,
                )
            except (ValidationError, ValueError) as exc:
                rejected.append(
                    RejectedRow(
                        row_number=idx,
                        message_id=message_id or "<missing>",
                        error=str(exc),
                    )
                )
                continue

            records.append(record)

    records.sort(key=lambda rec: (TAG_PRIORITY[rec.tag], rec.message_id))

    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDNAMES)
        writer.writeheader()
        for rec in records:
            writer.writerow(rec.model_dump())

    return TriageSummary(records=records, rejected=rejected, output_path=dst)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fault-triage",
        description="Triage an overnight vehicle fault CSV into a priority-sorted output CSV.",
    )
    parser.add_argument("input_csv", help="Path to the input overnight fault CSV.")
    parser.add_argument(
        "-o",
        "--output",
        dest="output_csv",
        default=None,
        help="Path to the output triaged CSV (default: <input>_triaged.csv).",
    )
    args = parser.parse_args(argv)

    summary = triage_csv(args.input_csv, args.output_csv)
    print(
        f"Triaged {len(summary.records)} record(s) -> {summary.output_path} "
        f"({len(summary.rejected)} rejected)."
    )
    if summary.rejected:
        print("Rejected rows:", file=sys.stderr)
        for item in summary.rejected:
            print(
                f"  Row {item.row_number} (message_id={item.message_id}): {item.error}",
                file=sys.stderr,
            )
    return 0
