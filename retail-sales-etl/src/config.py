import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INCOMING_DIR = PROJECT_ROOT / "data" / "incoming"
QUARANTINE_DIR = PROJECT_ROOT / "data" / "quarantine"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"


def get_pg_dsn() -> str:
    if os.getenv("PG_DSN"):
        return os.environ["PG_DSN"]
    host = os.getenv("PG_HOST", "localhost")
    port = os.getenv("PG_PORT", "5432")
    db = os.getenv("PG_DB", "retail_dw")
    user = os.getenv("PG_USER", "airflow")
    password = os.getenv("PG_PASSWORD", "airflow")
    return f"dbname={db} user={user} password={password} host={host} port={port}"
