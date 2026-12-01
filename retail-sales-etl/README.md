# Retail Sales ETL Pipeline

Batch ETL pipeline built with Python, pandas, PostgreSQL, and Apache Airflow.

## Quickstart (Docker)
1. Start PostgreSQL and Airflow: docker compose up -d --build
2. Open Airflow UI at http://localhost:8080 (airflow / airflow), unpause retail_sales_etl_pipeline, and trigger a run.
3. Query fact_sales: docker compose exec postgres psql -U airflow -d retail_dw -c "SELECT * FROM fact_sales;"

## Local Run
pip install -r requirements.txt
export PG_DSN="dbname=retail_dw user=airflow password=airflow host=localhost port=5432"
python -m src.pipeline
pytest -v
