# Real-Time Streaming Analytics Dashboard

End-to-end streaming analytics stack for e-commerce clickstream: a Kafka
producer emits live user events, PySpark Structured Streaming computes 1-minute
windowed aggregations (orders/min, revenue by region, views/min) with a
traffic-anomaly detector, writes the time-series metrics to InfluxDB, and
Grafana renders live dashboards. Everything runs locally with Docker Compose.

## Architecture

```mermaid
flowchart LR
    P[Clickstream producer<br/>page_view / add_to_cart / purchase] -->|JSON events| K[(Apache Kafka<br/>topic: clickstream, 3 partitions)]
    K --> S[PySpark Structured Streaming<br/>watermarked 1-min windows + anomaly detection]
    S -->|line protocol| I[(InfluxDB 1.8<br/>orders_per_minute,<br/>revenue_by_region,<br/>page_views_per_minute)]
    I --> G[Grafana<br/>provisioned dashboard]
```

## Metrics written by the Spark job

| Measurement | Fields | Tags | Meaning |
|---|---|---|---|
| `orders_per_minute` | `orders`, `revenue` | — | Purchases and revenue per 1-min window |
| `revenue_by_region` | `orders`, `revenue` | `region` | Revenue split per region (NA/EU/APAC/LATAM) |
| `page_views_per_minute` | `views`, `anomaly_score`, `anomaly_flag` | — | Views per minute + anomaly detection |

**Anomaly detection:** each completed window is compared with the running
distribution of the last 30 windows. `anomaly_score = views / baseline`;
`anomaly_flag = true` when the count exceeds `mean + 2 * stddev` of the recent
baseline. The producer schedules a traffic burst (~90 s in, 6x for 60 s), so
the flag and score spike in Grafana without needing real incidents.

Each window is written to InfluxDB exactly once (once its end has passed the
75 s late-event grace period), with three retrying HTTP line-protocol writes.

## Dashboard (auto-provisioned)

- **Orders per minute** — time series
- **Revenue by region** — stacked time series, table legend with last value
- **Page views per minute** — bars
- **Traffic anomaly score** — threshold at 2x baseline (red), spike during bursts
- **Purchases / Revenue — last 5 minutes** — stat panels

## Repository layout

```
├── docker-compose.yml          # Kafka (KRaft), producer, Spark, InfluxDB, Grafana
├── producer/
│   ├── clickstream_producer.py # JSON event generator with scheduled traffic burst
│   └── Dockerfile
├── spark/
│   ├── streaming_job.py        # Structured Streaming: windows, watermark, anomaly
│   └── Dockerfile              # python:3.11 + JDK 17 + pyspark 3.5.1
└── grafana/
    ├── provisioning/datasources/influxdb.yml
    ├── provisioning/dashboards/provider.yml
    └── dashboards/clickstream_dashboard.json
```

## Run it

```bash
docker compose up -d --build
# first Spark start pulls the Kafka connector from Maven Central (internet needed)

open http://localhost:3000          # admin / admin
#   -> dashboard "Clickstream Analytics — Real-Time Dashboard"
```

Watch it live:

```bash
docker compose logs -f producer | grep -E "sent|BURST"
docker compose logs -f spark   | grep -E "views:|ANOMALY"
curl -s "http://localhost:8086/query?db=metrics&q=select%20count(views)%20from%20page_views_per_minute"
```

At `t+90s` the producer enters a 6x burst for 60 s: views/min jump, the anomaly
panel turns red, and revenue ramps from the higher conversion rate.

## Notes

- **Kafka in KRaft mode** (no ZooKeeper), single broker, replication factor 1 —
  sized for a laptop, tuned via env vars (`RATE`, `BURST_*`, topic partitions).
- **Watermarking**: 60 s watermark on `event_time` with `update` output mode;
  windows are only persisted once complete (75 s grace), keeping each metric
  write idempotent.
- **Checkpointing**: per-query checkpoint locations under a named volume, so
  restarting the Spark container resumes offsets instead of reprocessing.
- **Bare-metal option**: `pip install -r requirements.txt`, run Kafka/InfluxDB
  yourself, then `spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1 spark/streaming_job.py`.
