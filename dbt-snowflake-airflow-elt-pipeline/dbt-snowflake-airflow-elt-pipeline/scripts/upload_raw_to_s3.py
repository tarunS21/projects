"""Upload the raw seed CSVs to the S3 raw zone, laid out the way the DAG's
S3KeySensor expects them:

    s3://<RAW_S3_BUCKET>/raw/orders/<YYYY-MM-DD>/raw_orders.csv
    s3://<RAW_S3_BUCKET>/raw/customers/<YYYY-MM-DD>/raw_customers.csv
    s3://<RAW_S3_BUCKET>/raw/order_items/<YYYY-MM-DD>/raw_order_items.csv

Usage:
    python scripts/upload_raw_to_s3.py --bucket data-raw [--date 2026-12-04]
"""

import argparse
import datetime as dt
import os

import boto3

SEEDS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "dbt", "ecommerce_analytics", "seeds",
)

FILES = [
    ("raw_orders.csv", "raw/orders"),
    ("raw_customers.csv", "raw/customers"),
    ("raw_order_items.csv", "raw/order_items"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", required=True, help="Raw-zone S3 bucket")
    parser.add_argument("--date", default=dt.date.today().isoformat(),
                        help="Landing partition date (YYYY-MM-DD)")
    args = parser.parse_args()

    s3 = boto3.client("s3")
    for filename, prefix in FILES:
        local_path = os.path.join(SEEDS, filename)
        key = f"{prefix}/{args.date}/{filename}"
        s3.upload_file(local_path, args.bucket, key)
        print(f"uploaded s3://{args.bucket}/{key}")


if __name__ == "__main__":
    main()
