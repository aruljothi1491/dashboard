#!/usr/bin/env python3
"""Find AWS CSV rows that may indicate avoidable daily spend.

Expected columns: date,service,resource_id,region,state,cost_usd,daily_budget_usd.
Each row represents one resource for one day; idle resources with non-zero
spend and resources over their daily budget are reported.
"""

import argparse
import csv
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_COLUMNS = (
    "date",
    "service",
    "resource_id",
    "region",
    "state",
    "cost_usd",
    "daily_budget_usd",
)


def load_rows(csv_path):
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        missing = [column for column in REQUIRED_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("missing required columns: " + ", ".join(missing))

        rows = []
        for row_number, row in enumerate(reader, start=2):
            try:
                day = date.fromisoformat(row["date"].strip())
                cost = Decimal(row["cost_usd"].strip())
                budget = Decimal(row["daily_budget_usd"].strip())
            except (AttributeError, InvalidOperation, ValueError) as error:
                raise ValueError(f"row {row_number}: invalid date or USD amount") from error

            if not cost.is_finite() or not budget.is_finite() or cost < 0 or budget < 0:
                raise ValueError(f"row {row_number}: USD amounts must be finite and non-negative")

            rows.append(
                {
                    "date": day.isoformat(),
                    "service": row["service"].strip(),
                    "resource_id": row["resource_id"].strip(),
                    "region": row["region"].strip(),
                    "state": row["state"].strip().lower(),
                    "cost": cost,
                    "budget": budget,
                    "row_number": row_number,
                }
            )

    return rows


def findings_for(rows):
    findings = []
    for row in rows:
        resource = f"{row['service']} {row['resource_id']} ({row['region']})"
        if row["cost"] > row["budget"]:
            findings.append(
                f"{row['date']} row {row['row_number']}: {resource} spent "
                f"${row['cost']:.2f}, above daily budget ${row['budget']:.2f}"
            )
        if row["state"] == "idle" and row["cost"] > 0:
            findings.append(
                f"{row['date']} row {row['row_number']}: {resource} is idle "
                f"but incurred ${row['cost']:.2f}"
            )
    return findings


def main():
    parser = argparse.ArgumentParser(description="Check AWS daily cost data for possible leaks.")
    parser.add_argument(
        "csv_file",
        nargs="?",
        type=Path,
        default=Path(__file__).with_name("sample_aws.csv"),
        help="CSV to inspect (defaults to sample_aws.csv next to this script)",
    )
    args = parser.parse_args()

    try:
        rows = load_rows(args.csv_file)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    findings = findings_for(rows)
    if findings:
        print("Potential cost leaks:")
        for finding in findings:
            print(f"- {finding}")
        return 1

    print(f"No potential cost leaks found in {len(rows)} row(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
