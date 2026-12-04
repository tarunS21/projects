"""Glue ETL job: joins cleansed video stats with categories, deduplicates,
computes engagement metrics and writes partitioned Parquet to the curated zone.

The transformation core runs both on AWS Glue 4.0 and locally with plain
Spark (python glue_jobs/youtube_analytics_etl.py --bucket <b> --local) so the
logic can be developed and tested without an AWS account.

Curated outputs (Athena tables after the curated crawler runs):
  s3://<bucket>/curated/video_stats/     partitioned by trending_date
  s3://<bucket>/curated/category_daily/  partitioned by trending_date
"""

import sys

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

CLEANSED_STATS = "cleansed/video_stats"
CLEANSED_CATEGORIES = "cleansed/categories"
CURATED_STATS = "curated/video_stats"
CURATED_CATEGORY_DAILY = "curated/category_daily"


def build_session(local=False):
    builder = (SparkSession.builder
               .appName("youtube-analytics-etl")
               .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
               .config("spark.sql.shuffle.partitions", "8"))
    if local:
        builder = builder.master("local[*]")
    return builder.getOrCreate()


def normalize_trending_date(col):
    """Accept both ISO dates and Kaggle's yy.dd.mm format -> ISO yyyy-mm-dd."""
    parts = F.split(col, r"\.")
    return (F.when(col.rlike(r"^\d{2}\.\d{2}\.\d{2}$"),
                   F.format_string("20%s-%s-%s",
                                   parts.getItem(0), parts.getItem(2),
                                   parts.getItem(1)))
            .otherwise(col))


def transform(spark, bucket):
    base = f"s3://{bucket}/" if bucket else "./data/"

    stats = (spark.read
             .option("recursiveFileLookup", "true")
             .json(f"{base}{CLEANSED_STATS}/"))

    categories = (spark.read
                  .option("recursiveFileLookup", "true")
                  .json(f"{base}{CLEANSED_CATEGORIES}/"))

    # ------------------------------------------------------------- cleansing
    stats = stats.withColumn("trending_date", normalize_trending_date(F.col("trending_date")))
    stats = (stats
             .withColumn("views", F.col("views").cast("long"))
             .withColumn("likes", F.col("likes").cast("long"))
             .withColumn("dislikes", F.col("dislikes").cast("long"))
             .withColumn("comment_count", F.col("comment_count").cast("long"))
             .withColumn("category_id", F.col("category_id").cast("int")))

    stats = stats.filter(
        F.col("video_id").isNotNull()
        & F.col("trending_date").isNotNull()
        & F.col("views").isNotNull()
    )

    # one row per (video, trending day): keep the highest-views snapshot
    window = Window.partitionBy("video_id", "trending_date").orderBy(F.col("views").desc())
    stats = (stats.withColumn("_rn", F.row_number().over(window))
             .filter(F.col("_rn") == 1)
             .drop("_rn"))

    # ---------------------------------------------------------------- enrich
    joined = (stats
              .join(categories, on="category_id", how="left")
              .withColumn(
                  "engagement_rate",
                  F.round(
                      F.when(F.col("views") > 0,
                             (F.coalesce(F.col("likes"), F.lit(0))
                              + F.coalesce(F.col("dislikes"), F.lit(0)))
                             / F.col("views")),
                      4)
              ))

    # ----------------------------------------------------------------- write
    (joined.write.mode("overwrite")
     .partitionBy("trending_date")
     .parquet(f"{base}{CURATED_STATS}/"))

    daily = (joined.groupBy("trending_date", "category_id", "category_title")
             .agg(F.count("*").alias("trending_videos"),
                  F.sum("views").alias("total_views"),
                  F.sum(F.coalesce(F.col("likes"), F.lit(0))).alias("total_likes")))
    (daily.write.mode("overwrite")
     .partitionBy("trending_date")
     .parquet(f"{base}{CURATED_CATEGORY_DAILY}/"))

    return {"video_stats_rows": joined.count(),
            "category_daily_rows": daily.count()}


def main():
    in_glue = False
    try:
        # Glue runtime -------------------------------------------------------
        from awsglue.context import GlueContext
        from awsglue.job import Job
        from awsglue.utils import getResolvedOptions

        args = getResolvedOptions(sys.argv, ["JOB_NAME", "BUCKET"])
        glue_context = GlueContext(SparkContextForGlue())
        spark = glue_context.spark_session
        job = Job(glue_context)
        job.init(args["JOB_NAME"], args)
        bucket = args["BUCKET"]
        in_glue = True
    except Exception:
        # Local Spark fallback ------------------------------------------------
        import argparse

        parser = argparse.ArgumentParser()
        parser.add_argument("--bucket", default="",
                            help="S3 bucket; empty -> read ./data/ locally")
        parser.add_argument("--local", action="store_true")
        args = parser.parse_args()
        bucket = args.bucket
        spark = build_session(local=True)

    result = transform(spark, bucket)
    print(f"ETL result: {result}")

    if in_glue:
        job.commit()


def SparkContextForGlue():
    from pyspark import SparkContext
    return SparkContext()


if __name__ == "__main__":
    main()
