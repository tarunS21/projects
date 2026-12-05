# AWS Cloud ETL Pipeline for YouTube Analytics

Serverless ETL data lake that ingests raw YouTube trending data (CSV + JSON),
converts and cleanses it with Lambda triggers, runs serverless Spark
transformations in AWS Glue, catalogs everything with Glue Crawlers, and
exposes curated Parquet data for ad-hoc SQL in Amazon Athena.

## Architecture

```mermaid
flowchart TD
    subgraph raw["S3 raw zone"]
        C[trending_videos.csv] 
        J[US_category_id.json]
    end
    C -->|ObjectCreated trigger| L1[Lambda: video_stats_converter<br/>validate, type-cast, dedupe, gzip JSON-lines]
    J -->|ObjectCreated trigger| L2[Lambda: categories_normalizer<br/>flatten category JSON]
    L1 --> CS[S3 cleansed/video_stats/]
    L2 --> CC[S3 cleansed/categories/]
    CS --> G[AWS Glue ETL job<br/>join + dedupe + engagement metrics]
    CC --> G
    G --> CUR[S3 curated/<br/>Parquet partitioned by trending_date]
    CR1[Glue Crawler: cleansed] --> CAT[(Glue Data Catalog)]
    CR2[Glue Crawler: curated] --> CAT
    CUR --> A[Athena workgroup<br/>ad-hoc analytical SQL]
```

### Zones

| Prefix | Content | Producer |
|---|---|---|
| `raw/` | Original CSV + JSON as received | `scripts/upload_to_s3.py` |
| `cleansed/` | Validated, deduplicated gzip JSON-lines (+ `_quarantine/` for rejects) | Lambda functions |
| `curated/` | Parquet, partitioned by `trending_date`: `video_stats/`, `category_daily/` | Glue job |
| `athena-results/` | Query result sets | Athena |

## Repository layout

```
├── infrastructure/template.yaml        # CloudFormation: bucket, notifications,
│                                       #   IAM, Lambdas, Glue job, crawlers, Athena
├── lambdas/
│   ├── video_stats_converter/          # CSV -> validated JSON-lines (dedupe + quarantine)
│   │   ├── lambda_function.py          #   boto3 handler
│   │   └── transform.py                #   pure functions (unit-tested)
│   └── categories_normalizer/          # category JSON -> flat JSON lines
├── glue_jobs/youtube_analytics_etl.py  # Spark job (Glue 4.0 or local Spark)
├── athena/queries/*.sql                # 6 analytics queries
├── scripts/
│   ├── generate_sample_data.py         # synthetic Kaggle-schema dataset
│   ├── upload_to_s3.py                 # lands raw files (fires the Lambdas)
│   ├── run_athena_queries.py           # runs all queries, saves result CSVs
│   └── deploy.sh                       # one-command end-to-end deploy + run
└── tests/test_transformations.py       # pytest for the cleansing logic
```

## Quickstart (local, no AWS)

```bash
pip install pyspark pytest
python scripts/generate_sample_data.py            # writes build/sample_data
# mirror the lake layout for the local Spark run:
mkdir -p data/cleansed/video_stats data/cleansed/categories
python - <<'EOF'
import csv, gzip, json, sys
sys.path.insert(0, "lambdas/video_stats_converter")
from transform import clean_video_stats_rows, flatten_categories
rows = list(csv.DictReader(open("build/sample_data/raw/video_stats/trending_videos.csv")))
clean, rejected = clean_video_stats_rows(rows)
gzip.open("data/cleansed/video_stats/part-0000.json.gz", "wt").write("\n".join(json.dumps(r) for r in clean))
cat = json.load(open("build/sample_data/raw/categories/US_category_id.json"))
gzip.open("data/cleansed/categories/categories.json", "wt").write("\n".join(flatten_categories(cat)))
print(f"cleansed rows: {len(clean)}, quarantined: {len(rejected)}")
EOF
python glue_jobs/youtube_analytics_etl.py --local     # writes ./curated/...
pytest tests/ -q
```

The Glue job reads the same code path (`transform()`) as on AWS, so the local
run exercises exactly the production logic: date normalization, casts, null
filters, `(video_id, trending_date)` deduplication keeping the max-views
snapshot, category join, engagement metric, and dynamic-overwrite partitioned
Parquet outputs.

## Deploy to AWS

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh            # package -> CloudFormation -> data -> crawl -> Glue -> Athena
./scripts/deploy.sh --teardown # empty the lake bucket and delete the stack
```

`deploy.sh` performs, in order: Lambda packaging into a deploy bucket,
CloudFormation deploy (CAPABILITY_IAM), sample-data generation and raw-zone
upload (fires both Lambdas via S3 notifications), cleansed crawler, Glue ETL
run with state polling, curated crawler, then executes every Athena query and
saves result CSVs to `build/athena_results/`.

## Analytics queries (athena/queries/)

1. Top 10 videos by views
2. Views and likes by category
3. Daily trending volume
4. Top channels by cumulative views
5. Engagement rate by category (views > 100k, >= 3 videos)
6. Videos trending 3+ days (persistence)

## Design notes

- **Lambda conversions use only the Python standard library** (csv/json/gzip),
  so no Lambda layers or external packages are required to deploy.
- **Quarantine pattern**: rows failing null/type checks are written to
  `cleansed/_quarantine/` with a machine-readable reason instead of silently
  dropped — record counts always reconcile.
- **Deduplication**: Kaggle-style trending snapshots refresh while a video
  trends; both the Lambda (row level) and the Glue job (Spark `row_number()`
  window) keep the highest-views snapshot per `(video_id, trending_date)`.
- **Dynamic partition overwrite** (`spark.sql.sources.partitionOverwriteMode=dynamic`)
  so re-running the job for one date does not wipe other partitions.
- **Cost hygiene**: G.1X x 2 workers, 60-minute Glue timeout, crawlers on new
  folders only, single encrypted bucket, no public access.
