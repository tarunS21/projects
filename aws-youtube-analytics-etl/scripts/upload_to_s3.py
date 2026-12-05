"""Upload the generated sample dataset to the S3 raw zone.

The uploads fire the Lambda triggers (S3 notifications), starting the
cleansing stage of the pipeline.

Usage:
    python scripts/upload_to_s3.py --bucket <datalake-bucket> [--data-dir build/sample_data]
"""

import argparse
import os

import boto3


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--data-dir",
                        default=os.path.join(here, "..", "build", "sample_data"))
    args = parser.parse_args()

    s3 = boto3.client("s3")
    uploads = [
        ("raw/video_stats/trending_videos.csv", os.path.join(args.data_dir, "raw", "video_stats", "trending_videos.csv")),
        ("raw/categories/US_category_id.json", os.path.join(args.data_dir, "raw", "categories", "US_category_id.json")),
    ]
    for key, path in uploads:
        s3.upload_file(path, args.bucket, key)
        print(f"uploaded s3://{args.bucket}/{key} (Lambda trigger fired)")


if __name__ == "__main__":
    main()
