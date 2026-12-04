"""Lambda 1: CSV -> cleansed JSON-lines.

Triggered by S3 ObjectCreated on `raw/video_stats/*.csv`. Reads the raw CSV,
validates / type-casts / deduplicates rows (see transform.py), writes the
accepted rows to `cleansed/video_stats/<processing-date>/part-<n>.json.gz` and
rejected rows to `cleansed/_quarantine/<processing-date>/<file>.json.gz`.
"""

import csv
import datetime as dt
import gzip
import io
import json
import logging
import os

import boto3

from transform import clean_video_stats_rows

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")
CLEANSED_PREFIX = "cleansed/video_stats"
QUARANTINE_PREFIX = "cleansed/_quarantine"


def handler(event, context):
    results = []
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        logger.info("Processing s3://%s/%s", bucket, key)

        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(body)))
        clean, rejected = clean_video_stats_rows(rows)

        partition = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        base = os.path.basename(key)

        if clean:
            payload = "\n".join(json.dumps(row) for row in clean)
            out_key = f"{CLEANSED_PREFIX}/{partition}/part-{context.aws_request_id}.json.gz"
            s3.put_object(
                Bucket=bucket,
                Key=out_key,
                Body=gzip.compress(payload.encode("utf-8")),
                ContentType="application/json",
                ContentEncoding="gzip",
            )
            logger.info("Wrote %d accepted rows to s3://%s/%s",
                        len(clean), bucket, out_key)

        if rejected:
            payload = "\n".join(json.dumps(r) for r in rejected)
            quarantine_key = f"{QUARANTINE_PREFIX}/{partition}/{base}.rejections.json.gz"
            s3.put_object(
                Bucket=bucket,
                Key=quarantine_key,
                Body=gzip.compress(payload.encode("utf-8")),
                ContentType="application/json",
                ContentEncoding="gzip",
            )
            logger.warning("Quarantined %d rows to s3://%s/%s",
                           len(rejected), bucket, quarantine_key)

        results.append({
            "source_key": key,
            "accepted": len(clean),
            "rejected": len(rejected),
            "cleansed_key": out_key if clean else None,
        })

    return {"records": results}
