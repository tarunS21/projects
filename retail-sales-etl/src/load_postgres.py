import csv
import io
import pandas as pd
import psycopg2

from src.config import SQL_DIR


def load_to_postgres(clean_df: pd.DataFrame, dsn: str, source_file: str, metrics: dict) -> int:
    merge_sql = (SQL_DIR / "02_merge_mart.sql").read_text(encoding="utf-8")

    with psycopg2.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE stg_retail_sales;")

            if not clean_df.empty:
                buffer = io.StringIO()
                clean_df.to_csv(buffer, index=False, header=False, quoting=csv.QUOTE_MINIMAL)
                buffer.seek(0)
                cur.copy_expert("COPY stg_retail_sales FROM STDIN WITH (FORMAT csv, NULL '')", buffer)
                cur.execute(merge_sql)

            cur.execute(
                "INSERT INTO etl_run_logs (source_file, input_rows, quarantined_rows, deduped_rows, loaded_rows, status) "
                "VALUES (%s, %s, %s, %s, %s, %s);",
                (
                    source_file,
                    metrics["input_rows"],
                    metrics["quarantined_rows"],
                    metrics["deduped_rows"],
                    len(clean_df),
                    "SUCCESS",
                ),
            )

    return len(clean_df)
