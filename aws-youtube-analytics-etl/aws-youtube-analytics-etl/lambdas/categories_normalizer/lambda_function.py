"""Lambda 2: category JSON normalizer.

Triggered by S3 ObjectCreated on `raw/categories/*.json`. Flattens the
YouTube-style category list into JSON lines and overwrites
`cleansed/categories/categories.json` (idempotent: one authoritative file).
"""

import gzip
import json
import logging

import boto3

from transform import flatten_categories

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")
OUTPUT_KEY = "cleansed/categories/categories.json"


def handler(event, context):
    outputs = []
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        logger.info("Processing s3://%s/%s", bucket, key)

        doc = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        lines = flatten_categories(doc)

        payload = "\n".join(lines)
        s3.put_object(
            Bucket=bucket,
            Key=OUTPUT_KEY,
            Body=gzip.compress(payload.encode("utf-8")),
            ContentType="application/json",
            ContentEncoding="gzip",
        )
        logger.info("Wrote %d categories to s3://%s/%s", len(lines), bucket, OUTPUT_KEY)
        outputs.append({"source_key": key, "categories": len(lines),
                        "output_key": OUTPUT_KEY})

    return {"records": outputs}
