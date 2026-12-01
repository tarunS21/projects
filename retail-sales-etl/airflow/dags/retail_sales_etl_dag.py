from datetime import datetime, timedelta
import logging
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

from src.config import INCOMING_DIR
from src.pipeline import process_file

logger = logging.getLogger(__name__)

default_args = {
    "owner": "tarun_sharma",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
}


def run_daily_sales_etl(**context):
    ds = context["ds"]
    dated_file = INCOMING_DIR / f"sales_{ds}.csv"
    target_file = dated_file if dated_file.exists() else INCOMING_DIR / "sample_sales.csv"

    if not target_file.exists():
        raise FileNotFoundError(f"No input CSV found at {dated_file} or {target_file}")

    metrics = process_file(Path(target_file), archive=False)
    logger.info("Airflow run summary | ds=%s | file=%s | metrics=%s", ds, target_file.name, metrics)
    return metrics


with DAG(
    dag_id="retail_sales_etl_pipeline",
    default_args=default_args,
    description="Validate retail sales CSVs, stage with COPY, and upsert star schema in PostgreSQL",
    start_date=datetime(2026, 11, 1),
    schedule="@daily",
    catchup=False,
    tags=["retail", "etl", "postgresql", "pandas"],
) as dag:
    etl_task = PythonOperator(
        task_id="validate_stage_and_load_sales",
        python_callable=run_daily_sales_etl,
    )
