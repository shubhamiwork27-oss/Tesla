import csv
import inspect
from pathlib import Path

from fault_triage.classifier import classify_fault
from fault_triage.cli import main, triage_csv


def test_classifier_never_accepts_hand_checked_columns() -> None:
    params = inspect.signature(classify_fault).parameters
    assert not any("hand_checked" in name for name in params)


def test_triage_csv_sorts_by_priority_and_reports_rejected_rows(tmp_path: Path, capsys) -> None:
    input_csv = tmp_path / "overnight.csv"
    output_csv = tmp_path / "triaged.csv"

    with input_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "message_id",
                "subject",
                "text",
                "codes",
                "hand_checked_safety_fault",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "message_id": "MSG-200",
                "subject": "Heated seat",
                "text": "Passenger heated seat is not warming.",
                "codes": "NONE",
                "hand_checked_safety_fault": "False",
            }
        )
        writer.writerow(
            {
                "message_id": "MSG-201",
                "subject": "Camera",
                "text": "Rear camera is frozen in reverse.",
                "codes": "NONE",
                "hand_checked_safety_fault": "False",
            }
        )
        writer.writerow(
            {
                "message_id": "MSG-202",
                "subject": "Brakes",
                "text": "Brake pedal is spongy and grinding.",
                "codes": "BRK_a001",
                "hand_checked_safety_fault": "False",
            }
        )
        writer.writerow(
            {
                "message_id": "",
                "subject": "Missing ID",
                "text": "Cupholder rattle.",
                "codes": "NONE",
                "hand_checked_safety_fault": "False",
            }
        )

    exit_code = main([str(input_csv), "-o", str(output_csv)])
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "1 rejected" in captured.out
    assert "Row 5" in captured.err

    with output_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert [row["message_id"] for row in rows] == ["MSG-202", "MSG-201", "MSG-200"]
    assert [row["tag"] for row in rows] == ["safety_urgent", "soon", "routine"]

    summary = triage_csv(input_csv, output_csv)
    assert len(summary.records) == 3
    assert len(summary.rejected) == 1
    assert summary.rejected[0].row_number == 5
