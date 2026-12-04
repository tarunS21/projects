"""Real-time clickstream analytics with PySpark Structured Streaming.

Consumes the `clickstream` Kafka topic, computes windowed aggregations, runs a
simple anomaly detector on traffic volume, and writes every completed window
to InfluxDB (line protocol) for Grafana.

Metrics written (all on 1-minute tumbling windows):
    orders_per_minute{orders, revenue}              purchases in the window
    revenue_by_region{region, orders, revenue}      revenue split per region
    page_views_per_minute{views, anomaly_score,
                          anomaly_flag}             views + traffic anomaly

Anomaly detection: each completed window's view count is compared with the
running distribution of recent windows (deque of the last 30). A flag is
raised when the count exceeds mean + 2 * stddev; anomaly_score is the ratio
views / baseline. The first 5 windows only build the baseline (flag=False).

Environment:
    KAFKA_BOOTSTRAP_SERVERS   default kafka:9092
    TOPIC                     default clickstream
    INFLUX_URL                default http://influxdb:8086
    INFLUX_DB                 default metrics
    CHECKPOINT_DIR            default /tmp/checkpoint (mount a volume in prod)
"""

import json
import os
import statistics
import time
from collections import deque
from datetime import datetime, timedelta, timezone

import requests
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPIC = os.getenv("TOPIC", "clickstream")
INFLUX_URL = os.getenv("INFLUX_URL", "http://influxdb:8086")
INFLUX_DB = os.getenv("INFLUX_DB", "metrics")
CHECKPOINT_DIR = os.getenv("CHECKPOINT_DIR", "/tmp/checkpoint")

EVENT_SCHEMA = StructType([
    StructField("event_id", StringType()),
    StructField("event_type", StringType()),
    StructField("event_time", TimestampType()),
    StructField("user_id", StringType()),
    StructField("session_id", StringType()),
    StructField("region", StringType()),
    StructField("device", StringType()),
    StructField("product_id", StringType()),
    StructField("product_name", StringType()),
    StructField("product_category", StringType()),
    StructField("price", DoubleType()),
    StructField("quantity", IntegerType()),
])

WINDOW_GRACE = timedelta(seconds=75)   # let late events land before writing
recent_views = deque(maxlen=30)        # baseline for anomaly detection
written_windows = set()                # each completed window written once


# ----------------------------------------------------------------- InfluxDB
def write_influx(points):
    if not points:
        return
    body = "\n".join(points)
    for attempt in range(3):
        try:
            resp = requests.post(
                f"{INFLUX_URL}/write",
                params={"db": INFLUX_DB},
                data=body,
                timeout=10,
            )
            if resp.status_code in (200, 204):
                return
            print(f"influx write attempt {attempt + 1}: HTTP {resp.status_code}: {resp.text[:200]}")
        except requests.RequestException as exc:
            print(f"influx write attempt {attempt + 1} failed: {exc}")
        time.sleep(2)
    raise RuntimeError("InfluxDB write failed after 3 retries")


def epoch_ns(window_start) -> int:
    return int(window_start.timestamp() * 1_000_000_000)


# ------------------------------------------------------------ batch handlers
def handle_orders(batch_df, batch_id):
    cutoff = datetime.now(timezone.utc) - WINDOW_GRACE
    rows = (batch_df.filter(F.col("window.end") <= F.lit(cutoff))
            .select(F.col("window.start").alias("start"),
                    "orders", "revenue")
            .orderBy(F.col("window.start"))
            .collect())
    points = [
        f"orders_per_minute orders={r['orders']}i,"
        f"revenue={float(r['revenue'] or 0):.2f} {epoch_ns(r['start'])}"
        for r in rows
    ]
    write_influx(points)
    if points:
        print(f"orders: wrote {len(points)} completed windows")


def handle_revenue_by_region(batch_df, batch_id):
    cutoff = datetime.now(timezone.utc) - WINDOW_GRACE
    rows = (batch_df.filter(F.col("window.end") <= F.lit(cutoff))
            .select(F.col("window.start").alias("start"),
                    "region", "orders", "revenue")
            .orderBy(F.col("window.start"))
            .collect())
    points = [
        f"revenue_by_region,region={r['region']} orders={r['orders']}i,"
        f"revenue={float(r['revenue'] or 0):.2f} {epoch_ns(r['start'])}"
        for r in rows
    ]
    write_influx(points)
    if points:
        print(f"revenue_by_region: wrote {len(points)} points")


def handle_views(batch_df, batch_id):
    cutoff = datetime.now(timezone.utc) - WINDOW_GRACE
    rows = (batch_df.filter(F.col("window.end") <= F.lit(cutoff))
            .select(F.col("window.start").alias("start"), "views")
            .orderBy(F.col("window.start"))
            .collect())

    points = []
    for row in rows:
        start = row["start"]
        if start in written_windows:
            continue
        written_windows.add(start)

        count = int(row["views"])
        baseline = statistics.mean(recent_views) if recent_views else float(count)
        score = (count / baseline) if baseline else 1.0
        flag = False
        if len(recent_views) >= 5:
            std = statistics.stdev(recent_views)
            flag = count > statistics.mean(recent_views) + 2 * std
        recent_views.append(count)

        points.append(
            f"page_views_per_minute views={count}i,"
            f"anomaly_score={score:.3f},anomaly_flag={str(flag).lower()} "
            f"{epoch_ns(start)}"
        )
        marker = "  ANOMALY" if flag else ""
        print(f"views: window={start:%H:%M} count={count:>6} score={score:.2f}{marker}")
    write_influx(points)


# --------------------------------------------------------------------- main
def main():
    spark = (SparkSession.builder
             .appName("clickstream-metrics")
             .config("spark.sql.shuffle.partitions", "4")
             .config("spark.sql.session.timeZone", "UTC")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    raw = (spark.readStream
           .format("kafka")
           .option("kafka.bootstrap.servers", BOOTSTRAP)
           .option("subscribe", TOPIC)
           .option("startingOffsets", "latest")
           .option("maxOffsetsPerTrigger", 50000)
           .option("failOnDataLoss", "false")
           .load())

    events = (raw.select(F.from_json(F.col("value").cast("string"), EVENT_SCHEMA)
                         .alias("e"))
              .select("e.*")
              .withWatermark("event_time", "60 seconds"))

    purchases = events.filter(F.col("event_type") == "purchase")
    page_views = events.filter(F.col("event_type") == "page_view")

    orders = (purchases
              .groupBy(F.window("event_time", "1 minute"))
              .agg(F.count(F.lit(1)).alias("orders"),
                   F.coalesce(F.sum("price"), F.lit(0.0)).alias("revenue")))

    by_region = (purchases
                 .groupBy(F.window("event_time", "1 minute"), F.col("region"))
                 .agg(F.count(F.lit(1)).alias("orders"),
                      F.coalesce(F.sum("price"), F.lit(0.0)).alias("revenue")))

    views = (page_views
             .groupBy(F.window("event_time", "1 minute"))
             .agg(F.count(F.lit(1)).alias("views")))

    queries = [
        (orders.writeStream
         .outputMode("update")
         .foreachBatch(handle_orders), "orders"),
        (by_region.writeStream
         .outputMode("update")
         .foreachBatch(handle_revenue_by_region), "revenue_by_region"),
        (views.writeStream
         .outputMode("update")
         .foreachBatch(handle_views), "views"),
    ]

    for query, name in queries:
        query.trigger(processingTime="30 seconds") \
             .option("checkpointLocation", f"{CHECKPOINT_DIR}/{name}") \
             .start()

    print(f"streaming: kafka={BOOTSTRAP}/{TOPIC} -> influx={INFLUX_URL}/{INFLUX_DB}")
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
