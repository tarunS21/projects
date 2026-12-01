from pathlib import Path

base = Path("retail-sales-etl")
for d in ["airflow/dags", "data/incoming", "data/quarantine", "data/processed", "sql", "src", "tests"]:
    (base / d).mkdir(parents=True, exist_ok=True)
for keep in ["data/quarantine", "data/processed"]:
    (base / keep / ".gitkeep").write_text("", encoding="utf-8")

files = {
    "README.md": (
        "# Retail Sales ETL Pipeline\n\n"
        "Batch ETL pipeline built with Python, pandas, PostgreSQL, and Apache Airflow.\n\n"
        "## Quickstart (Docker)\n"
        "1. Start PostgreSQL and Airflow: docker compose up -d --build\n"
        "2. Open Airflow UI at http://localhost:8080 (airflow / airflow), unpause retail_sales_etl_pipeline, and trigger a run.\n"
        "3. Query fact_sales: docker compose exec postgres psql -U airflow -d retail_dw -c \"SELECT * FROM fact_sales;\"\n\n"
        "## Local Run\n"
        "pip install -r requirements.txt\n"
        "export PG_DSN=\"dbname=retail_dw user=airflow password=airflow host=localhost port=5432\"\n"
        "python -m src.pipeline\n"
        "pytest -v\n"
    ),
    "requirements.txt": "pandas==2.2.3\npsycopg2-binary==2.9.10\npytest==8.3.4\npython-dotenv==1.0.1\n",
    ".env.example": "PG_HOST=localhost\nPG_PORT=5432\nPG_DB=retail_dw\nPG_USER=airflow\nPG_PASSWORD=airflow\n",
    ".gitignore": "__pycache__/\n*.py[cod]\n.venv/\nvenv/\n.env\nairflow/logs/\nairflow/webserver_config.py\ndata/quarantine/*.csv\ndata/processed/*.csv\n",
    "docker-compose.yml": (
        'version: "3.8"\n\n'
        "services:\n"
        "  postgres:\n"
        "    image: postgres:15\n"
        "    container_name: retail_etl_postgres\n"
        "    environment:\n"
        "      POSTGRES_USER: ${PG_USER:-airflow}\n"
        "      POSTGRES_PASSWORD: ${PG_PASSWORD:-airflow}\n"
        "      POSTGRES_DB: ${PG_DB:-retail_dw}\n"
        "    ports:\n"
        '      - "5432:5432"\n'
        "    volumes:\n"
        "      - pg_data:/var/lib/postgresql/data\n"
        "      - ./sql/01_schema.sql:/docker-entrypoint-initdb.d/01_schema.sql:ro\n"
        "    healthcheck:\n"
        '      test: ["CMD-SHELL", "pg_isready -U airflow -d retail_dw"]\n'
        "      interval: 5s\n"
        "      timeout: 5s\n"
        "      retries: 10\n\n"
        "  airflow-init:\n"
        "    image: apache/airflow:2.10.2-python3.11\n"
        "    depends_on:\n"
        "      postgres:\n"
        "        condition: service_healthy\n"
        "    environment:\n"
        "      AIRFLOW__CORE__EXECUTOR: LocalExecutor\n"
        "      AIRFLOW__DATABASE__SQL_ALCHEMY_CONN: postgresql+psycopg2://airflow:airflow@postgres:5432/retail_dw\n"
        '      AIRFLOW__CORE__LOAD_EXAMPLES: "false"\n'
        "      PYTHONPATH: /opt/airflow/project\n"
        "    volumes:\n"
        "      - ./airflow/dags:/opt/airflow/dags\n"
        "      - ./:/opt/airflow/project\n"
        "    entrypoint: /bin/bash\n"
        "    command:\n"
        "      - -c\n"
        "      - |\n"
        "        pip install --no-cache-dir -r /opt/airflow/project/requirements.txt &&\n"
        "        airflow db migrate &&\n"
        "        airflow users create --username airflow --password airflow --firstname Tarun --lastname Sharma --role Admin --email admin@example.com || true\n\n"
        "  airflow-webserver:\n"
        "    image: apache/airflow:2.10.2-python3.11\n"
        "    container_name: retail_etl_webserver\n"
        "    depends_on:\n"
        "      airflow-init:\n"
        "        condition: service_completed_successfully\n"
        "    environment:\n"
        "      AIRFLOW__CORE__EXECUTOR: LocalExecutor\n"
        "      AIRFLOW__DATABASE__SQL_ALCHEMY_CONN: postgresql+psycopg2://airflow:airflow@postgres:5432/retail_dw\n"
        '      AIRFLOW__CORE__LOAD_EXAMPLES: "false"\n'
        "      PYTHONPATH: /opt/airflow/project\n"
        "      PG_HOST: postgres\n"
        '      PG_PORT: "5432"\n'
        "      PG_DB: retail_dw\n"
        "      PG_USER: airflow\n"
        "      PG_PASSWORD: airflow\n"
        "    ports:\n"
        '      - "8080:8080"\n'
        "    volumes:\n"
        "      - ./airflow/dags:/opt/airflow/dags\n"
        "      - ./:/opt/airflow/project\n"
        '    command: bash -c "pip install --no-cache-dir -r /opt/airflow/project/requirements.txt && airflow webserver"\n\n'
        "  airflow-scheduler:\n"
        "    image: apache/airflow:2.10.2-python3.11\n"
        "    container_name: retail_etl_scheduler\n"
        "    depends_on:\n"
        "      airflow-init:\n"
        "        condition: service_completed_successfully\n"
        "    environment:\n"
        "      AIRFLOW__CORE__EXECUTOR: LocalExecutor\n"
        "      AIRFLOW__DATABASE__SQL_ALCHEMY_CONN: postgresql+psycopg2://airflow:airflow@postgres:5432/retail_dw\n"
        '      AIRFLOW__CORE__LOAD_EXAMPLES: "false"\n'
        "      PYTHONPATH: /opt/airflow/project\n"
        "      PG_HOST: postgres\n"
        '      PG_PORT: "5432"\n'
        "      PG_DB: retail_dw\n"
        "      PG_USER: airflow\n"
        "      PG_PASSWORD: airflow\n"
        "    volumes:\n"
        "      - ./airflow/dags:/opt/airflow/dags\n"
        "      - ./:/opt/airflow/project\n"
        '    command: bash -c "pip install --no-cache-dir -r /opt/airflow/project/requirements.txt && airflow scheduler"\n\n'
        "volumes:\n"
        "  pg_data:\n"
    ),
    "sql/01_schema.sql": (
        "CREATE TABLE IF NOT EXISTS dim_customer (\n"
        "    customer_id VARCHAR(50) PRIMARY KEY,\n"
        "    customer_name VARCHAR(150) NOT NULL,\n"
        "    email VARCHAR(150),\n"
        "    country VARCHAR(100) NOT NULL,\n"
        "    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS dim_product (\n"
        "    product_id VARCHAR(50) PRIMARY KEY,\n"
        "    product_name VARCHAR(200) NOT NULL,\n"
        "    category VARCHAR(100) NOT NULL,\n"
        "    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),\n"
        "    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS fact_sales (\n"
        "    order_item_id VARCHAR(64) PRIMARY KEY,\n"
        "    order_id VARCHAR(64) NOT NULL,\n"
        "    customer_id VARCHAR(50) NOT NULL REFERENCES dim_customer(customer_id),\n"
        "    product_id VARCHAR(50) NOT NULL REFERENCES dim_product(product_id),\n"
        "    order_date DATE NOT NULL,\n"
        "    quantity INTEGER NOT NULL CHECK (quantity > 0),\n"
        "    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),\n"
        "    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),\n"
        "    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n"
        ");\n\n"
        "CREATE INDEX IF NOT EXISTS idx_fact_sales_order_date ON fact_sales(order_date);\n"
        "CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_id ON fact_sales(customer_id);\n"
        "CREATE INDEX IF NOT EXISTS idx_fact_sales_product_id ON fact_sales(product_id);\n\n"
        "CREATE TABLE IF NOT EXISTS stg_retail_sales (\n"
        "    order_item_id VARCHAR(64),\n"
        "    order_id VARCHAR(64),\n"
        "    customer_id VARCHAR(50),\n"
        "    customer_name VARCHAR(150),\n"
        "    email VARCHAR(150),\n"
        "    country VARCHAR(100),\n"
        "    product_id VARCHAR(50),\n"
        "    product_name VARCHAR(200),\n"
        "    category VARCHAR(100),\n"
        "    order_date DATE,\n"
        "    quantity INTEGER,\n"
        "    unit_price NUMERIC(12, 2),\n"
        "    total_amount NUMERIC(14, 2)\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS etl_run_logs (\n"
        "    run_id SERIAL PRIMARY KEY,\n"
        "    source_file VARCHAR(255) NOT NULL,\n"
        "    input_rows INTEGER NOT NULL,\n"
        "    quarantined_rows INTEGER NOT NULL,\n"
        "    deduped_rows INTEGER NOT NULL,\n"
        "    loaded_rows INTEGER NOT NULL,\n"
        "    status VARCHAR(32) NOT NULL,\n"
        "    ran_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n"
        ");\n"
    ),
    "sql/02_merge_mart.sql": (
        "INSERT INTO dim_customer (customer_id, customer_name, email, country)\n"
        "SELECT DISTINCT ON (customer_id)\n"
        "    customer_id,\n"
        "    COALESCE(NULLIF(customer_name, ''), 'Unknown'),\n"
        "    NULLIF(email, ''),\n"
        "    COALESCE(NULLIF(country, ''), 'Unknown')\n"
        "FROM stg_retail_sales\n"
        "ORDER BY customer_id, order_date DESC\n"
        "ON CONFLICT (customer_id) DO UPDATE SET\n"
        "    customer_name = EXCLUDED.customer_name,\n"
        "    email = COALESCE(EXCLUDED.email, dim_customer.email),\n"
        "    country = EXCLUDED.country,\n"
        "    updated_at = CURRENT_TIMESTAMP;\n\n"
        "INSERT INTO dim_product (product_id, product_name, category, unit_price)\n"
        "SELECT DISTINCT ON (product_id)\n"
        "    product_id,\n"
        "    COALESCE(NULLIF(product_name, ''), 'Unknown Product'),\n"
        "    COALESCE(NULLIF(category, ''), 'Uncategorized'),\n"
        "    unit_price\n"
        "FROM stg_retail_sales\n"
        "ORDER BY product_id, order_date DESC\n"
        "ON CONFLICT (product_id) DO UPDATE SET\n"
        "    product_name = EXCLUDED.product_name,\n"
        "    category = EXCLUDED.category,\n"
        "    unit_price = EXCLUDED.unit_price,\n"
        "    updated_at = CURRENT_TIMESTAMP;\n\n"
        "INSERT INTO fact_sales (\n"
        "    order_item_id, order_id, customer_id, product_id,\n"
        "    order_date, quantity, unit_price, total_amount\n"
        ")\n"
        "SELECT\n"
        "    s.order_item_id, s.order_id, c.customer_id, p.product_id,\n"
        "    s.order_date, s.quantity, s.unit_price, s.total_amount\n"
        "FROM stg_retail_sales s\n"
        "JOIN dim_customer c ON s.customer_id = c.customer_id\n"
        "JOIN dim_product p ON s.product_id = p.product_id\n"
        "ON CONFLICT (order_item_id) DO UPDATE SET\n"
        "    order_id = EXCLUDED.order_id,\n"
        "    customer_id = EXCLUDED.customer_id,\n"
        "    product_id = EXCLUDED.product_id,\n"
        "    order_date = EXCLUDED.order_date,\n"
        "    quantity = EXCLUDED.quantity,\n"
        "    unit_price = EXCLUDED.unit_price,\n"
        "    total_amount = EXCLUDED.total_amount,\n"
        "    loaded_at = CURRENT_TIMESTAMP;\n"
    ),
    "src/__init__.py": "",
    "src/config.py": (
        "import os\n"
        "from pathlib import Path\n\n"
        "PROJECT_ROOT = Path(__file__).resolve().parent.parent\n"
        'INCOMING_DIR = PROJECT_ROOT / "data" / "incoming"\n'
        'QUARANTINE_DIR = PROJECT_ROOT / "data" / "quarantine"\n'
        'PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"\n'
        'SQL_DIR = PROJECT_ROOT / "sql"\n\n\n'
        "def get_pg_dsn() -> str:\n"
        '    if os.getenv("PG_DSN"):\n'
        '        return os.environ["PG_DSN"]\n'
        '    host = os.getenv("PG_HOST", "localhost")\n'
        '    port = os.getenv("PG_PORT", "5432")\n'
        '    db = os.getenv("PG_DB", "retail_dw")\n'
        '    user = os.getenv("PG_USER", "airflow")\n'
        '    password = os.getenv("PG_PASSWORD", "airflow")\n'
        '    return f"dbname={db} user={user} password={password} host={host} port={port}"\n'
    ),
    "src/validate_and_clean.py": (
        "from pathlib import Path\n"
        "import pandas as pd\n\n"
        'REQUIRED_KEYS = ["order_item_id", "order_id", "customer_id", "product_id", "order_date"]\n\n'
        "OUTPUT_COLUMNS = [\n"
        '    "order_item_id", "order_id", "customer_id", "customer_name", "email", "country",\n'
        '    "product_id", "product_name", "category", "order_date", "quantity", "unit_price", "total_amount",\n'
        "]\n\n\n"
        "def validate_and_clean(input_csv: Path, quarantine_dir: Path) -> tuple[pd.DataFrame, dict]:\n"
        "    quarantine_dir.mkdir(parents=True, exist_ok=True)\n"
        "    df = pd.read_csv(input_csv, dtype=str)\n\n"
        "    if df.empty:\n"
        "        return pd.DataFrame(columns=OUTPUT_COLUMNS), {\n"
        '            "input_rows": 0, "quarantined_rows": 0, "deduped_rows": 0, "clean_rows": 0,\n'
        "        }\n\n"
        "    for col in df.columns:\n"
        "        df[col] = df[col].where(df[col].isna(), df[col].str.strip())\n\n"
        '    df["quantity_num"] = pd.to_numeric(df.get("quantity"), errors="coerce")\n'
        '    df["unit_price_num"] = pd.to_numeric(df.get("unit_price"), errors="coerce")\n'
        '    df["order_date_parsed"] = pd.to_datetime(df.get("order_date"), format="%Y-%m-%d", errors="coerce").dt.date\n\n'
        '    null_key_mask = df[REQUIRED_KEYS].isna().any(axis=1) | (df[REQUIRED_KEYS] == "").any(axis=1)\n'
        "    invalid_amount_mask = (\n"
        '        df["quantity_num"].isna()\n'
        '        | (df["quantity_num"] <= 0)\n'
        '        | (df["quantity_num"] % 1 != 0)\n'
        '        | df["unit_price_num"].isna()\n'
        '        | (df["unit_price_num"] < 0)\n'
        "    )\n"
        '    invalid_date_mask = df["order_date_parsed"].isna()\n\n'
        "    bad_mask = null_key_mask | invalid_amount_mask | invalid_date_mask\n"
        "    quarantined = df[bad_mask].copy()\n\n"
        "    if not quarantined.empty:\n"
        "        reasons = []\n"
        "        for idx in quarantined.index:\n"
        "            row_reasons = []\n"
        "            if null_key_mask.loc[idx]:\n"
        '                row_reasons.append("null_or_missing_key")\n'
        "            if invalid_amount_mask.loc[idx]:\n"
        '                row_reasons.append("invalid_quantity_or_price")\n'
        "            if invalid_date_mask.loc[idx]:\n"
        '                row_reasons.append("invalid_order_date")\n'
        '            reasons.append(";".join(row_reasons))\n\n'
        '        quarantined["quarantine_reason"] = reasons\n'
        '        quarantined.drop(columns=["quantity_num", "unit_price_num", "order_date_parsed"]).to_csv(\n'
        '            quarantine_dir / f"quarantine_{input_csv.name}", index=False\n'
        "        )\n\n"
        "    valid = df[~bad_mask].copy()\n"
        "    if valid.empty:\n"
        "        return pd.DataFrame(columns=OUTPUT_COLUMNS), {\n"
        '            "input_rows": len(df), "quarantined_rows": len(quarantined), "deduped_rows": 0, "clean_rows": 0,\n'
        "        }\n\n"
        '    valid["quantity"] = valid["quantity_num"].astype(int)\n'
        '    valid["unit_price"] = valid["unit_price_num"].round(2)\n'
        '    valid["order_date"] = valid["order_date_parsed"]\n\n'
        '    if "total_amount" in valid.columns:\n'
        '        parsed_total = pd.to_numeric(valid["total_amount"], errors="coerce")\n'
        '        valid["total_amount"] = parsed_total.fillna(valid["quantity"] * valid["unit_price"]).round(2)\n'
        "    else:\n"
        '        valid["total_amount"] = (valid["quantity"] * valid["unit_price"]).round(2)\n\n'
        '    for optional_col in ["customer_name", "email", "country", "product_name", "category"]:\n'
        "        if optional_col not in valid.columns:\n"
        '            valid[optional_col] = ""\n'
        "        else:\n"
        '            valid[optional_col] = valid[optional_col].fillna("")\n\n'
        "    raw_valid_count = len(valid)\n"
        '    valid = valid.sort_values("order_date").drop_duplicates(subset=["order_item_id"], keep="last")\n\n'
        "    clean_df = valid[OUTPUT_COLUMNS].reset_index(drop=True)\n"
        "    metrics = {\n"
        '        "input_rows": len(df),\n'
        '        "quarantined_rows": len(quarantined),\n'
        '        "deduped_rows": raw_valid_count - len(clean_df),\n'
        '        "clean_rows": len(clean_df),\n'
        "    }\n"
        "    return clean_df, metrics\n"
    ),
    "src/load_postgres.py": (
        "import csv\n"
        "import io\n"
        "import pandas as pd\n"
        "import psycopg2\n\n"
        "from src.config import SQL_DIR\n\n\n"
        "def load_to_postgres(clean_df: pd.DataFrame, dsn: str, source_file: str, metrics: dict) -> int:\n"
        '    merge_sql = (SQL_DIR / "02_merge_mart.sql").read_text(encoding="utf-8")\n\n'
        "    with psycopg2.connect(dsn) as conn:\n"
        "        with conn.cursor() as cur:\n"
        '            cur.execute("TRUNCATE TABLE stg_retail_sales;")\n\n'
        "            if not clean_df.empty:\n"
        "                buffer = io.StringIO()\n"
        "                clean_df.to_csv(buffer, index=False, header=False, quoting=csv.QUOTE_MINIMAL)\n"
        "                buffer.seek(0)\n"
        '                cur.copy_expert("COPY stg_retail_sales FROM STDIN WITH (FORMAT csv, NULL \'\')", buffer)\n'
        "                cur.execute(merge_sql)\n\n"
        "            cur.execute(\n"
        '                "INSERT INTO etl_run_logs (source_file, input_rows, quarantined_rows, deduped_rows, loaded_rows, status) "\n'
        '                "VALUES (%s, %s, %s, %s, %s, %s);",\n'
        "                (\n"
        "                    source_file,\n"
        '                    metrics["input_rows"],\n'
        '                    metrics["quarantined_rows"],\n'
        '                    metrics["deduped_rows"],\n'
        "                    len(clean_df),\n"
        '                    "SUCCESS",\n'
        "                ),\n"
        "            )\n\n"
        "    return len(clean_df)\n"
    ),
    "src/pipeline.py": (
        "import logging\n"
        "from pathlib import Path\n"
        "import shutil\n\n"
        "from src.config import INCOMING_DIR, PROCESSED_DIR, QUARANTINE_DIR, get_pg_dsn\n"
        "from src.load_postgres import load_to_postgres\n"
        "from src.validate_and_clean import validate_and_clean\n\n"
        'logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s - %(message)s")\n'
        "logger = logging.getLogger(__name__)\n\n\n"
        "def process_file(csv_path: Path, archive: bool = False) -> dict:\n"
        "    dsn = get_pg_dsn()\n"
        '    logger.info("Starting ETL for file: %s", csv_path.name)\n\n'
        "    clean_df, metrics = validate_and_clean(csv_path, QUARANTINE_DIR)\n"
        "    loaded_rows = load_to_postgres(clean_df, dsn, csv_path.name, metrics)\n"
        '    metrics["loaded_rows"] = loaded_rows\n\n'
        "    if archive:\n"
        "        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)\n"
        "        shutil.move(str(csv_path), str(PROCESSED_DIR / csv_path.name))\n\n"
        '    logger.info("Completed ETL for %s | metrics=%s", csv_path.name, metrics)\n'
        "    return metrics\n\n\n"
        "def run_batch(archive: bool = False) -> list[dict]:\n"
        '    csv_files = sorted(INCOMING_DIR.glob("*.csv"))\n'
        "    if not csv_files:\n"
        '        logger.warning("No CSV files found in %s", INCOMING_DIR)\n'
        "        return []\n"
        "    return [process_file(f, archive=archive) for f in csv_files]\n\n\n"
        'if __name__ == "__main__":\n'
        "    run_batch(archive=False)\n"
    ),
    "airflow/dags/retail_sales_etl_dag.py": (
        "from datetime import datetime, timedelta\n"
        "import logging\n"
        "from pathlib import Path\n\n"
        "from airflow import DAG\n"
        "from airflow.operators.python import PythonOperator\n\n"
        "from src.config import INCOMING_DIR\n"
        "from src.pipeline import process_file\n\n"
        "logger = logging.getLogger(__name__)\n\n"
        "default_args = {\n"
        '    "owner": "tarun_sharma",\n'
        '    "depends_on_past": False,\n'
        '    "retries": 3,\n'
        '    "retry_delay": timedelta(minutes=2),\n'
        '    "retry_exponential_backoff": True,\n'
        "}\n\n\n"
        "def run_daily_sales_etl(**context):\n"
        '    ds = context["ds"]\n'
        '    dated_file = INCOMING_DIR / f"sales_{ds}.csv"\n'
        '    target_file = dated_file if dated_file.exists() else INCOMING_DIR / "sample_sales.csv"\n\n'
        "    if not target_file.exists():\n"
        '        raise FileNotFoundError(f"No input CSV found at {dated_file} or {target_file}")\n\n'
        "    metrics = process_file(Path(target_file), archive=False)\n"
        '    logger.info("Airflow run summary | ds=%s | file=%s | metrics=%s", ds, target_file.name, metrics)\n'
        "    return metrics\n\n\n"
        "with DAG(\n"
        '    dag_id="retail_sales_etl_pipeline",\n'
        "    default_args=default_args,\n"
        '    description="Validate retail sales CSVs, stage with COPY, and upsert star schema in PostgreSQL",\n'
        "    start_date=datetime(2026, 11, 1),\n"
        '    schedule="@daily",\n'
        "    catchup=False,\n"
        '    tags=["retail", "etl", "postgresql", "pandas"],\n'
        ") as dag:\n"
        "    etl_task = PythonOperator(\n"
        '        task_id="validate_stage_and_load_sales",\n'
        "        python_callable=run_daily_sales_etl,\n"
        "    )\n"
    ),
    "data/incoming/sample_sales.csv": (
        "order_item_id,order_id,customer_id,customer_name,email,country,product_id,product_name,category,order_date,quantity,unit_price,total_amount\n"
        "OI-1001,ORD-501,CUST-01,Aarav Verma,aarav@example.com,India,PROD-11,Wireless Mouse,Electronics,2026-11-20,2,799.00,1598.00\n"
        "OI-1002,ORD-501,CUST-01,Aarav Verma,aarav@example.com,India,PROD-12,Mechanical Keyboard,Electronics,2026-11-20,1,3499.00,3499.00\n"
        "OI-1003,ORD-502,CUST-02,Neha Singh,neha@example.com,India,PROD-13,USB-C Hub,Accessories,2026-11-21,3,1250.00,3750.00\n"
        "OI-1003,ORD-502,CUST-02,Neha Singh,neha@example.com,India,PROD-13,USB-C Hub,Accessories,2026-11-22,3,1250.00,3750.00\n"
        "OI-1004,ORD-503,,Missing Customer,ghost@example.com,India,PROD-11,Wireless Mouse,Electronics,2026-11-22,1,799.00,799.00\n"
        "OI-1005,ORD-504,CUST-03,Rohan Mehta,rohan@example.com,India,PROD-14,Laptop Stand,Accessories,2026-11-22,-2,999.00,-1998.00\n"
        "OI-1006,ORD-505,CUST-04,Priya Nair,priya@example.com,India,PROD-15,Monitor Arm,Furniture,bad-date,1,4500.00,4500.00\n"
        "OI-1007,ORD-506,CUST-04,Priya Nair,priya@example.com,India,PROD-15,Monitor Arm,Furniture,2026-11-23,1,4500.00,4500.00\n"
    ),
    "tests/test_validate_and_clean.py": (
        "from pathlib import Path\n"
        "from src.validate_and_clean import validate_and_clean\n\n\n"
        "def test_validate_quarantine_and_dedup(tmp_path: Path):\n"
        '    raw_csv = tmp_path / "sales.csv"\n'
        "    raw_csv.write_text(\n"
        '        "order_item_id,order_id,customer_id,customer_name,email,country,product_id,product_name,category,order_date,quantity,unit_price,total_amount\\n"\n'
        '        "OI-1,O-1,C-1,Alice,a@test.com,India,P-1,Mouse,Tech,2026-11-01,2,500.00,1000.00\\n"\n'
        '        "OI-1,O-1,C-1,Alice,a@test.com,India,P-1,Mouse,Tech,2026-11-02,2,500.00,1000.00\\n"\n'
        '        ",O-2,C-2,Bob,b@test.com,India,P-2,Keyboard,Tech,2026-11-02,1,1500.00,1500.00\\n"\n'
        '        "OI-3,O-3,C-3,Cara,c@test.com,India,P-2,Keyboard,Tech,2026-11-02,0,1500.00,0.00\\n",\n'
        '        encoding="utf-8",\n'
        "    )\n\n"
        '    quarantine_dir = tmp_path / "quarantine"\n'
        "    clean_df, metrics = validate_and_clean(raw_csv, quarantine_dir)\n\n"
        '    assert metrics["input_rows"] == 4\n'
        '    assert metrics["quarantined_rows"] == 2\n'
        '    assert metrics["deduped_rows"] == 1\n'
        '    assert metrics["clean_rows"] == 1\n'
        "    assert len(clean_df) == 1\n"
        '    assert str(clean_df.loc[0, "order_date"]) == "2026-11-02"\n'
        '    assert (quarantine_dir / "quarantine_sales.csv").exists()\n'
    ),
}

for rel_path, content in files.items():
    target = base / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

print("Created project folder at:", base.resolve())