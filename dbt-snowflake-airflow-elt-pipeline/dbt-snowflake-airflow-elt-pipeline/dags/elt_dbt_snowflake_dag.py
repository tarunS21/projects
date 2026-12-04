"""
ELT orchestration DAG: raw-data availability check -> dbt run -> dbt test ->
row-count reconciliation log, with Slack alerting on failure.

Flow
----
1. Branch on SKIP_S3_SENSOR:
   - wait_for_s3_raw_file   : S3KeySensor waits for raw/orders/<ds>/*.csv
   - wait_for_local_seed_file : FileSensor fallback for local development
2. dbt_run   : executes staging -> intermediate -> mart models in the
               warehouse, passing the logical date as the load_date var.
3. dbt_test  : schema tests, singular tests and row-count reconciliation.
4. log_row_counts : writes a structured JSON run log with per-table row
               counts (or the captured error) for reconciliation/auditing.

Any task failure triggers a Slack webhook notification (no-op if
SLACK_WEBHOOK_URL is not configured).
"""

import json
import logging
import os
from datetime import datetime, timedelta

import requests
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import BranchPythonOperator, PythonOperator
from airflow.providers.amazon.aws.sensors.s3 import S3KeySensor
from airflow.sensors.filesystem import FileSensor

DBT_PROJECT_DIR = os.getenv("DBT_PROJECT_DIR", "/opt/dbt/ecommerce_analytics")
DBT_PROFILES_DIR = os.getenv("DBT_PROFILES_DIR", "/opt/dbt")
RAW_S3_BUCKET = os.getenv("RAW_S3_BUCKET", "data-raw")
SEED_FILE_PATH = os.path.join(DBT_PROJECT_DIR, "seeds", "raw_orders.csv")
ROW_COUNT_LOG_DIR = os.path.join(
    os.getenv("AIRFLOW_HOME", "/opt/airflow"), "logs", "row_counts"
)

MART_LAYERS = {
    "staging": ["stg_customers", "stg_orders", "stg_order_items"],
    "intermediate": ["int_orders_enriched", "int_customer_order_stats"],
    "core": ["fct_orders", "dim_customers"],
    "finance": ["daily_revenue", "category_monthly"],
}

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Callbacks
# --------------------------------------------------------------------------
def notify_slack(context):
    """Post a failure alert to the configured Slack webhook."""
    webhook = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook:
        logger.warning("SLACK_WEBHOOK_URL not set - skipping Slack alert.")
        return
    ti = context.get("ti")
    message = (
        ":red_circle: *ELT pipeline failure*\n"
        f"*DAG:* {context.get('dag').dag_id if context.get('dag') else 'n/a'}\n"
        f"*Task:* {ti.task_id if ti else 'n/a'} (try {ti.try_number if ti else '-'})\n"
        f"*Logical date:* {context.get('ts', 'n/a')}\n"
        f"*Exception:* `{str(context.get('exception'))[:400]}`"
    )
    try:
        requests.post(webhook, json={"text": message}, timeout=10)
    except Exception:  # never mask the original failure with an alert error
        logger.exception("Failed to send Slack alert.")


# --------------------------------------------------------------------------
# Task callables
# --------------------------------------------------------------------------
def choose_data_source(**context):
    """Route to the S3 sensor, or to the local-file fallback in dev."""
    skip_s3 = os.getenv("SKIP_S3_SENSOR", "false").lower() == "true"
    if skip_s3:
        logger.info("SKIP_S3_SENSOR=true -> using local seed-file sensor.")
        return "wait_for_local_seed_file"
    return "wait_for_s3_raw_file"


def log_row_counts(**context):
    """Capture per-table row counts into a structured JSON run log.

    Reads the warehouse through snowflake-connector-python when
    SNOWFLAKE_ACCOUNT is configured, otherwise through DuckDB on the local
    target. Any error is captured in the log entry and re-raised so the
    failure-alerting callback fires.
    """
    ds = context["ds"]
    run_id = context["run_id"]
    counts, error = {}, None

    try:
        if os.getenv("SNOWFLAKE_ACCOUNT"):
            import snowflake.connector

            base_schema = os.getenv("SNOWFLAKE_SCHEMA", "ANALYTICS")
            conn = snowflake.connector.connect(
                account=os.environ["SNOWFLAKE_ACCOUNT"],
                user=os.environ["SNOWFLAKE_USER"],
                password=os.environ["SNOWFLAKE_PASSWORD"],
                database=os.environ["SNOWFLAKE_DATABASE"],
                warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
            )
            cursor = conn.cursor()
            for layer, tables in MART_LAYERS.items():
                for table in tables:
                    fq = f"{base_schema}_{layer}.{table.upper()}"
                    cursor.execute(f"SELECT COUNT(*) FROM {fq}")
                    counts[fq] = cursor.fetchone()[0]
            cursor.close()
            conn.close()
        else:
            import duckdb

            db_path = os.getenv("DBT_DUCKDB_PATH", "/opt/dbt/warehouse.duckdb")
            con = duckdb.connect(db_path, read_only=True)
            for layer, tables in MART_LAYERS.items():
                for table in tables:
                    fq = f"main_{layer}.{table}"
                    counts[fq] = con.execute(
                        f"SELECT COUNT(*) FROM {fq}"
                    ).fetchone()[0]
            con.close()
    except Exception as exc:  # capture, log, then surface to Airflow/Slack
        error = f"{type(exc).__name__}: {exc}"
        logger.exception("Row-count reconciliation failed.")
        raise

    finally:
        os.makedirs(ROW_COUNT_LOG_DIR, exist_ok=True)
        log_entry = {
            "logical_date": ds,
            "run_id": run_id,
            "load_date": ds,
            "row_counts": counts,
            "error": error,
        }
        log_path = os.path.join(ROW_COUNT_LOG_DIR, f"{ds}.json")
        with open(log_path, "w", encoding="utf-8") as fh:
            json.dump(log_entry, fh, indent=2)
        logger.info("Row-count run log written to %s: %s", log_path, counts)

    return counts


# --------------------------------------------------------------------------
# DAG
# --------------------------------------------------------------------------
default_args = {
    "owner": "tarun.sharma",
    "depends_on_past": False,
    "email_on_failure": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": notify_slack,
}

with DAG(
    dag_id="elt_dbt_snowflake",
    description="S3 raw-data sensor -> dbt run -> dbt test -> row-count log",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["dbt", "elt", "snowflake", "analytics-engineering"],
) as dag:

    choose_source = BranchPythonOperator(
        task_id="choose_data_source",
        python_callable=choose_data_source,
    )

    wait_for_s3_raw_file = S3KeySensor(
        task_id="wait_for_s3_raw_file",
        bucket_name=RAW_S3_BUCKET,
        bucket_key="raw/orders/{{ ds }}/*.csv",
        wildcard_match=True,
        poke_interval=60,
        timeout=60 * 60 * 3,
        mode="reschedule",
    )

    wait_for_local_seed_file = FileSensor(
        task_id="wait_for_local_seed_file",
        filepath=SEED_FILE_PATH,
        poke_interval=15,
        timeout=60 * 10,
        mode="poke",
    )

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=(
            f"dbt run --project-dir {DBT_PROJECT_DIR} "
            f"--profiles-dir {DBT_PROFILES_DIR} "
            "--vars '{\"load_date\": \"{{ ds }}\"}'"
        ),
        trigger_rule="none_failed",  # skipped sensor branch must not block
    )

    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            f"dbt test --project-dir {DBT_PROJECT_DIR} "
            f"--profiles-dir {DBT_PROFILES_DIR}"
        ),
        trigger_rule="all_success",
    )

    row_counts = PythonOperator(
        task_id="log_row_counts",
        python_callable=log_row_counts,
    )

    choose_source >> [wait_for_s3_raw_file, wait_for_local_seed_file]
    [wait_for_s3_raw_file, wait_for_local_seed_file] >> dbt_run
    dbt_run >> dbt_test >> row_counts
