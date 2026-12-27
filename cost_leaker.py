import csv
import sys
from collections import defaultdict
from pathlib import Path


def analyze_aws_csv(file_path: str):
    path = Path(file_path)
    if not path.exists():
        print(f"Error: File '{file_path}' not found.")
        return

    service_totals = defaultdict(float)
    ai_services = defaultdict(float)
    leak_flags = []

    with open(path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            print("Error: CSV appears empty or invalid.")
            return

        # Standard AWS Cost Explorer CSV columns usually look like:
        # "Service", "2026-11-01", "2026-12-01", ... or "Service total($)"
        service_col = reader.fieldnames[0]
        cost_cols = [
            col for col in reader.fieldnames[1:]
            if "total" not in col.lower() and col.strip() != ""
        ]

        for row in reader:
            service_name = (row.get(service_col) or "").strip()
            if not service_name or service_name.lower() in ("service total", "total costs"):
                continue

            monthly_costs = []
            for col in cost_cols:
                raw_val = (row.get(col) or "0").replace("$", "").replace(",", "").strip()
                try:
                    monthly_costs.append(float(raw_val))
                except ValueError:
                    monthly_costs.append(0.0)

            total = sum(monthly_costs)
            if total <= 0:
                continue

            service_totals[service_name] += total

            # Flag 1: AI / Bedrock / SageMaker Spend
            lower_name = service_name.lower()
            if any(k in lower_name for k in ("bedrock", "sagemaker", "rekognition", "comprehend")):
                ai_services[service_name] += total

            # Flag 2: Month-over-month spike (>30% increase)
            if len(monthly_costs) >= 2 and monthly_costs[-2] > 5:
                prev_m, curr_m = monthly_costs[-2], monthly_costs[-1]
                pct_change = ((curr_m - prev_m) / prev_m) * 100
                if pct_change > 30:
                    leak_flags.append(
                        f"SPIKE: {service_name} jumped {pct_change:.1f}% "
                        f"(${prev_m:.2f} -> ${curr_m:.2f})"
                    )

            # Flag 3: Common silent AWS cost leaks
            if "ec2 - other" in lower_name and total > 50:
                leak_flags.append(
                    f"CHECK: '{service_name}' is ${total:.2f} — often unattached EBS volumes, "
                    "old snapshots, or NAT Gateway data transfer."
                )
            elif "cloudwatch" in lower_name and total > 30:
                leak_flags.append(
                    f"CHECK: '{service_name}' is ${total:.2f} — review log retention policies "
                    "(default is Never Expire)."
                )

    total_spend = sum(service_totals.values())
    print("\n" + "=" * 55)
    print("   AWS & AI COST LEAK REPORT (CSV AUDIT)")
    print("=" * 55)
    print(f"Total Analyzed Spend: ${total_spend:,.2f}\n")

    print("--- Top 5 Cost Drivers ---")
    for svc, cost in sorted(service_totals.items(), key=lambda x: x[1], reverse=True)[:5]:
        share = (cost / total_spend * 100) if total_spend else 0
        print(f"  {svc:<38} ${cost:>8,.2f} ({share:.1f}%)")

    if ai_services:
        print("\n--- AI / Bedrock Spend ---")
        for svc, cost in ai_services.items():
            print(f"  {svc:<38} ${cost:>8,.2f}")
        print("  -> Action: Check prompt caching, token limits, and model routing.")

    print("\n--- Actionable Leak & Spike Flags ---")
    if leak_flags:
        for flag in leak_flags:
            print(f"  [!] {flag}")
    else:
        print("  No major spikes (>30%) detected in this CSV.")

    print("=" * 55 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python cost_leak_checker.py <path_to_aws_cost_explorer.csv>")
        sys.exit(1)
    analyze_aws_csv(sys.argv[1])
