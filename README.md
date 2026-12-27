# AWS Cost Leak Checker

This repository includes a Python script that analyzes AWS Cost Explorer CSV exports and reports cost drivers, AI/Bedrock spend, monthly spikes, and common cost-leak indicators.

## Files

- `cost_leak_checker.py` - analyzes AWS cost CSV exports
- `sample_aws.csv` - sample Cost Explorer data
- `cost_leaker.py` - alternative CSV cost analyzer

## Run

```bash
python cost_leak_checker.py sample_aws.csv
```

## Sample output

```text
=======================================================
   AWS & AI COST LEAK REPORT (CSV AUDIT)
=======================================================
Total Analyzed Spend: $1,579.00

--- Top 5 Cost Drivers ---
  Amazon EC2 - Compute                   $  930.00 (58.9%)
  EC2 - Other                            $  305.00 (19.3%)
  Amazon Bedrock                         $  205.00 (13.0%)
  Amazon CloudWatch                      $   77.00 (4.9%)
  Amazon S3                              $   62.00 (3.9%)

--- AI / Bedrock Spend ---
  Amazon Bedrock                         $  205.00
  -> Action: Check prompt caching, token limits, and model routing.

--- Actionable Leak & Spike Flags ---
  [!] SPIKE: EC2 - Other jumped 77.3% ($110.00 -> $195.00)
  [!] CHECK: 'EC2 - Other' is $305.00 - often unattached EBS volumes, old snapshots, or NAT Gateway data transfer
  [!] SPIKE: Amazon Bedrock jumped 312.5% ($40.00 -> $165.00)
  [!] SPIKE: Amazon CloudWatch jumped 108.0% ($25.00 -> $52.00)
  [!] CHECK: 'Amazon CloudWatch' is $77.00 - review log retention policies (default is Never Expire)
=======================================================
```
