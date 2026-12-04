# End-to-End ELT Pipeline with dbt, Snowflake & Airflow

Analytics-engineering pipeline that orchestrates layered dbt transformations in
the warehouse with Apache Airflow, waits for raw data to land in S3, enforces
data quality with dbt tests, and alerts failures to Slack.

> **Run it with zero cloud setup:** the default target is a local DuckDB
> warehouse fed by the bundled seed CSVs. Swap one flag to point the exact same
> DAG and dbt project at Snowflake.

## Architecture

```mermaid
flowchart LR
    A[S3 raw zone<br/>raw/orders/ds/*.csv] -->|S3KeySensor| D[Airflow DAG<br/>elt_dbt_snowflake]
    L[Local seed files] -->|FileSensor fallback| D
    D -->|dbt run| W[(Warehouse<br/>Snowflake / DuckDB)]
    D -->|dbt test| W
    D -->|row counts| J[(JSON run logs)]
    W --> M[marts: fct_orders, dim_customers,<br/>daily_revenue, category_monthly]
    D -. failure .-> S[Slack webhook]
```

| Layer | Materialization | Contents |
|---|---|---|
| `staging` | views | Dedup + type-cast raw tables: `stg_customers`, `stg_orders`, `stg_order_items` |
| `intermediate` | views | `int_orders_enriched`, `int_customer_order_stats` |
| `marts.core` | tables | `fct_orders`, `dim_customers` (lifecycle segmentation) |
| `marts.finance` | tables | `daily_revenue`, `category_monthly` |

## Repository layout

```
├── dags/elt_dbt_snowflake_dag.py    # Airflow DAG (sensor -> run -> test -> log)
├── dbt/
│   ├── profiles.yml                 # DuckDB (default) + Snowflake targets
│   └── ecommerce_analytics/
│       ├── dbt_project.yml          # layering, materializations, load_date var
│       ├── macros/                  # adapter-dispatch + schema naming macros
│       ├── models/                  # staging / intermediate / marts
│       ├── seeds/                   # sample raw CSVs (generated, reproducible)
│       └── tests/                   # singular tests incl. row-count reconciliation
├── scripts/
│   ├── generate_sample_data.py      # regenerates the seeds deterministically
│   └── upload_raw_to_s3.py          # lands raw CSVs in the S3 raw zone
├── Dockerfile.airflow               # Airflow image with dbt installed
└── docker-compose.yml               # Airflow (webserver + scheduler + Postgres)
```

## Quickstart (local, no cloud)

```bash
pip install "dbt-core>=1.8" "dbt-duckdb>=1.8"
python scripts/generate_sample_data.py          # refresh seeds (optional)
mkdir -p dbt/warehouse && export DBT_DUCKDB_PATH=$PWD/dbt/warehouse/warehouse.duckdb
dbt seed   --project-dir dbt/ecommerce_analytics --profiles-dir dbt
dbt build  --project-dir dbt/ecommerce_analytics --profiles-dir dbt
```

`dbt build` runs every model + test. Expected: all pass, with the two stale
customer copies and two late order corrections deduplicated in staging.

### Airflow locally

```bash
cp .env.example .env                 # defaults run the local target
docker compose up airflow-init       # first run only (creates admin/admin)
docker compose up -d
# open http://localhost:8080, unpause elt_dbt_snowflake
```

With `SKIP_S3_SENSOR=true` the DAG branches to a FileSensor on the seed file
and runs dbt against DuckDB; row counts are logged to
`logs/row_counts/<ds>.json`.

## Production (Snowflake + S3 + Slack)

1. Grant the service user `TRANSFORMER` role on the database; raw tables live in
   the `RAW` schema (see the `raw` source in `models/staging/_staging__schema.yml`).
2. Fill `.env` with `SNOWFLAKE_*` credentials, `RAW_S3_BUCKET`, AWS keys and
   `SLACK_WEBHOOK_URL`; set `SKIP_S3_SENSOR=false`.
3. `docker compose up airflow-init && docker compose up -d`.
4. Land raw files: `python scripts/upload_raw_to_s3.py --bucket data-raw` —
   the daily partition `raw/orders/<ds>/` satisfies the S3KeySensor and the
   pipeline kicks off.

The DAG passes its logical date into dbt as `load_date`; the `daily_revenue`
mart stamps every row with `as_of_date` so each table is traceable to the run
that produced it.

## Data quality gates

- **Schema tests** — `unique` / `not_null` on all keys, `accepted_values` on
  order status and lifecycle stage, `relationships` from order facts to
  `dim_customers`.
- **Singular tests** — `assert_no_negative_revenue`,
  `assert_row_count_reconciliation` (staging order count must equal the fact
  count; a mismatch fails the run before publication).
- **Run logs** — the `log_row_counts` task captures per-layer row counts (or the
  captured exception) into structured JSON logs, giving a record-count audit
  trail per execution.
- **Alerting** — any task failure (retried twice first) posts a formatted alert
  to the Slack webhook; alerts degrade gracefully to log warnings when unset.

## Notes

- SQL is portable across targets: the `days_between` macro dispatches
  `DATEDIFF` syntax per adapter (`adapter.type`), so models run unchanged on
  Snowflake and DuckDB.
- Staging models use a `raw_source()` macro: seeds on the local target, a
  declared `source('raw', ...)` on Snowflake.
- Custom schemas are namespaced (`<target_schema>_staging`, `_core`, ...)
  through a `generate_schema_name` override, keeping layers isolated.
