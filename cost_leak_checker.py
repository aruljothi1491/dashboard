#!/usr/bin/env python3
"""Analyze AWS Cost Explorer CSV exports for spend trends and likely cost leaks."""

import argparse
import csv
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path


def parse_amount(value):
    if value is None:
        return Decimal("0")
    cleaned = str(value).replace("$", "").replace(",", "").strip()
    if not cleaned:
        return Decimal("0")
    try:
        amount = Decimal(cleaned)
        return amount if amount.is_finite() else Decimal("0")
    except InvalidOperation:
        return Decimal("0")


def analyze_cost_explorer(path):
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames:
            raise ValueError("CSV appears empty or invalid")

        service_col = reader.fieldnames[0]
        cost_cols = [
            col for col in reader.fieldnames[1:]
            if col.strip() and "total" not in col.lower()
        ]

        service_totals = defaultdict(Decimal)
        ai_services = defaultdict(Decimal)
        leak_flags = []

        for row in reader:
            service = (row.get(service_col) or "").strip()
            if not service or service.lower() in ("service total", "total costs", "total"):
                continue

            monthly_costs = [parse_amount(row.get(col)) for col in cost_cols]
            total = sum(monthly_costs, Decimal("0"))
            if total <= 0:
                continue

            service_totals[service] += total
            lower_name = service.lower()

            if any(keyword in lower_name for keyword in ("bedrock", "sagemaker", "rekognition", "comprehend")):
                ai_services[service] += total

            if len(monthly_costs) >= 2 and monthly_costs[-2] > 5:
                previous = monthly_costs[-2]
                current = monthly_costs[-1]
                percentage = ((current - previous) / previous) * 100
                if percentage > 30:
                    leak_flags.append(
                        f"SPIKE: {service} jumped {percentage:.1f}% "
                        f"(${previous:.2f} -> ${current:.2f})"
                    )

            if "ec2 - other" in lower_name and total > 50:
                leak_flags.append(
                    f"CHECK: '{service}' is ${total:.2f} - often unattached EBS volumes, "
                    "old snapshots, or NAT Gateway data transfer"
                )
            elif "cloudwatch" in lower_name and total > 30:
                leak_flags.append(
                    f"CHECK: '{service}' is ${total:.2f} - review log retention policies "
                    "(default is Never Expire)"
                )

    total_spend = sum(service_totals.values(), Decimal("0"))

    print("\n" + "=" * 55)
    print("   AWS & AI COST LEAK REPORT (CSV AUDIT)")
    print("=" * 55)
    print(f"Total Analyzed Spend: ${total_spend:,.2f}\n")

    print("--- Top 5 Cost Drivers ---")
    top_services = sorted(service_totals.items(), key=lambda item: item[1], reverse=True)[:5]
    for service, cost in top_services:
        share = (cost / total_spend * 100) if total_spend else Decimal("0")
        print(f"  {service:<38} ${cost:>8,.2f} ({share:.1f}%)")

    if ai_services:
        print("\n--- AI / Bedrock Spend ---")
        for service, cost in ai_services.items():
            print(f"  {service:<38} ${cost:>8,.2f}")
        print("  -> Action: Check prompt caching, token limits, and model routing.")

    print("\n--- Actionable Leak & Spike Flags ---")
    if leak_flags:
        for flag in leak_flags:
            print(f"  [!] {flag}")
    else:
        print("  No major spikes (>30%) detected in this CSV.")

    print("=" * 55 + "\n")


def analyze_resource_csv(path):
    required = ("date", "service", "resource_id", "region", "state", "cost_usd", "daily_budget_usd")
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        missing = [column for column in required if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("missing required columns: " + ", ".join(missing))

        findings = []
        row_count = 0
        for row_number, row in enumerate(reader, start=2):
            row_count += 1
            cost = parse_amount(row.get("cost_usd"))
            budget = parse_amount(row.get("daily_budget_usd"))
            service = (row.get("service") or "").strip()
            resource_id = (row.get("resource_id") or "").strip()
            region = (row.get("region") or "").strip()
            state = (row.get("state") or "").strip().lower()
            resource = f"{service} {resource_id} ({region})"

            if cost > budget:
                findings.append(f"{row.get('date', '').strip()} row {row_number}: {resource} spent ${cost:.2f}, above daily budget ${budget:.2f}")
            if state == "idle" and cost > 0:
                findings.append(f"{row.get('date', '').strip()} row {row_number}: {resource} is idle but incurred ${cost:.2f}")

    if findings:
        print("Potential cost leaks:")
        for finding in findings:
            print(f"- {finding}")
        return

    print(f"No potential cost leaks found in {row_count} row(s).")


def main():
    parser = argparse.ArgumentParser(description="Check AWS cost CSV data for possible leaks.")
    parser.add_argument("csv_file", nargs="?", type=Path, default=Path(__file__).with_name("sample_aws.csv"))
    args = parser.parse_args()

    try:
        if not args.csv_file.exists():
            raise FileNotFoundError(f"File '{args.csv_file}' not found")
        with args.csv_file.open("r", encoding="utf-8-sig", newline="") as csv_file:
            fields = csv.DictReader(csv_file).fieldnames or []
        if "Service" in fields:
            analyze_cost_explorer(args.csv_file)
        else:
            analyze_resource_csv(args.csv_file)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
