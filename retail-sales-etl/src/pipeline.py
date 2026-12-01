import logging
from pathlib import Path
import shutil

from src.config import INCOMING_DIR, PROCESSED_DIR, QUARANTINE_DIR, get_pg_dsn
from src.load_postgres import load_to_postgres
from src.validate_and_clean import validate_and_clean

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s - %(message)s")
logger = logging.getLogger(__name__)


def process_file(csv_path: Path, archive: bool = False) -> dict:
    dsn = get_pg_dsn()
    logger.info("Starting ETL for file: %s", csv_path.name)

    clean_df, metrics = validate_and_clean(csv_path, QUARANTINE_DIR)
    loaded_rows = load_to_postgres(clean_df, dsn, csv_path.name, metrics)
    metrics["loaded_rows"] = loaded_rows

    if archive:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(csv_path), str(PROCESSED_DIR / csv_path.name))

    logger.info("Completed ETL for %s | metrics=%s", csv_path.name, metrics)
    return metrics


def run_batch(archive: bool = False) -> list[dict]:
    csv_files = sorted(INCOMING_DIR.glob("*.csv"))
    if not csv_files:
        logger.warning("No CSV files found in %s", INCOMING_DIR)
        return []
    return [process_file(f, archive=archive) for f in csv_files]


if __name__ == "__main__":
    run_batch(archive=False)
