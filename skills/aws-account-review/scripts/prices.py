"""Refresh references/ec2-prices.json and rds-prices.json from the public AWS price files. For the skill's maintainer, not
for a review.

Usage:
    python prices.py

The files need no credentials and no IAM permission. The EC2 one is about 300 MB: it is read as a stream, not kept.
review.py uses the extracts to estimate what running instances and databases cost when the caller may not read Cost Explorer."""

import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

REGION = "us-east-1"  # shortcut: the one region review.py's other prices are for. Add regions here and there together.
SOURCE = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/{offer}/current/{region}/index.csv"
REFERENCES = Path(__file__).resolve().parent.parent / "references"
# an instance's UsageOperation: what its system is billed as
OPERATIONS = {"RunInstances": "Linux", "RunInstances:0002": "Windows", "RunInstances:0g00": "Ubuntu Pro",
              "RunInstances:0010": "Red Hat", "RunInstances:000g": "SUSE"}
# the price file's name for an engine: what DescribeDBInstances calls it. Oracle, SQL Server and Db2 prices depend on the licence.
ENGINES = {"PostgreSQL": "postgres", "MySQL": "mysql", "MariaDB": "mariadb", "Aurora PostgreSQL": "aurora-postgresql",
           "Aurora MySQL": "aurora-mysql"}


def ec2(row):
    """(operation, type) of an on-demand, shared-tenancy row with no licence beyond the system's."""
    if (row["operation"] in OPERATIONS and row["Tenancy"] == "Shared" and row["CapacityStatus"] == "Used"
            and row["MarketOption"] == "OnDemand" and "BoxUsage" in row["usageType"]):
        return row["operation"], row["Instance Type"]
    return None


def rds(row):
    """(engine, class) of a Single-AZ row; a standby in a second zone doubles it."""
    if row["Database Engine"] in ENGINES and row["Deployment Option"] == "Single-AZ" and row["usageType"].startswith("InstanceUsage:"):
        return ENGINES[row["Database Engine"]], row["Instance Type"]
    return None


OFFERS = {"AmazonEC2": ("ec2-prices.json", ec2, OPERATIONS), "AmazonRDS": ("rds-prices.json", rds, ENGINES.values())}


def extract(lines, pick, groups):
    """{"read": date, "hourly": {group: {type: price}}} from the rows pick names."""
    lines = iter(lines)
    published = ""
    for line in lines:
        if line.startswith('"Publication Date"'):
            published = line.split('"')[3][:10]
        if line.startswith('"OfferCode"'):
            break
    prices = {group: {} for group in groups}
    for row in csv.DictReader(lines):
        key = pick(row) if row["TermType"] == "OnDemand" and row["Unit"] == "Hrs" else None
        if key:
            prices[key[0]][key[1]] = float(row["PricePerUnit"])
    return {"read": published, "hourly": {group: dict(sorted(found.items())) for group, found in prices.items()}}


def main():
    for offer, (name, pick, groups) in OFFERS.items():
        source = SOURCE.format(offer=offer, region=REGION)
        with urllib.request.urlopen(source, timeout=60) as response:
            found = extract(io.TextIOWrapper(response, encoding="utf-8", newline=""), pick, groups)
        if not found["read"] or not all(found["hourly"].values()):
            sys.exit(f"{offer}: the price file's layout changed, {name} not written.")
        (REFERENCES / name).write_text(json.dumps({"source": source, "region": REGION, **found}, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")
        print(f"{name}: " + ", ".join(f"{group} {len(types)}" for group, types in found["hourly"].items()) + f"; published {found['read']}")


if __name__ == "__main__":
    main()
