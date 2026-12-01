from pathlib import Path
import pandas as pd

REQUIRED_KEYS = ["order_item_id", "order_id", "customer_id", "product_id", "order_date"]

OUTPUT_COLUMNS = [
    "order_item_id", "order_id", "customer_id", "customer_name", "email", "country",
    "product_id", "product_name", "category", "order_date", "quantity", "unit_price", "total_amount",
]


def validate_and_clean(input_csv: Path, quarantine_dir: Path) -> tuple[pd.DataFrame, dict]:
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_csv, dtype=str)

    if df.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS), {
            "input_rows": 0, "quarantined_rows": 0, "deduped_rows": 0, "clean_rows": 0,
        }

    for col in df.columns:
        df[col] = df[col].where(df[col].isna(), df[col].str.strip())

    df["quantity_num"] = pd.to_numeric(df.get("quantity"), errors="coerce")
    df["unit_price_num"] = pd.to_numeric(df.get("unit_price"), errors="coerce")
    df["order_date_parsed"] = pd.to_datetime(df.get("order_date"), format="%Y-%m-%d", errors="coerce").dt.date

    null_key_mask = df[REQUIRED_KEYS].isna().any(axis=1) | (df[REQUIRED_KEYS] == "").any(axis=1)
    invalid_amount_mask = (
        df["quantity_num"].isna()
        | (df["quantity_num"] <= 0)
        | (df["quantity_num"] % 1 != 0)
        | df["unit_price_num"].isna()
        | (df["unit_price_num"] < 0)
    )
    invalid_date_mask = df["order_date_parsed"].isna()

    bad_mask = null_key_mask | invalid_amount_mask | invalid_date_mask
    quarantined = df[bad_mask].copy()

    if not quarantined.empty:
        reasons = []
        for idx in quarantined.index:
            row_reasons = []
            if null_key_mask.loc[idx]:
                row_reasons.append("null_or_missing_key")
            if invalid_amount_mask.loc[idx]:
                row_reasons.append("invalid_quantity_or_price")
            if invalid_date_mask.loc[idx]:
                row_reasons.append("invalid_order_date")
            reasons.append(";".join(row_reasons))

        quarantined["quarantine_reason"] = reasons
        quarantined.drop(columns=["quantity_num", "unit_price_num", "order_date_parsed"]).to_csv(
            quarantine_dir / f"quarantine_{input_csv.name}", index=False
        )

    valid = df[~bad_mask].copy()
    if valid.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS), {
            "input_rows": len(df), "quarantined_rows": len(quarantined), "deduped_rows": 0, "clean_rows": 0,
        }

    valid["quantity"] = valid["quantity_num"].astype(int)
    valid["unit_price"] = valid["unit_price_num"].round(2)
    valid["order_date"] = valid["order_date_parsed"]

    if "total_amount" in valid.columns:
        parsed_total = pd.to_numeric(valid["total_amount"], errors="coerce")
        valid["total_amount"] = parsed_total.fillna(valid["quantity"] * valid["unit_price"]).round(2)
    else:
        valid["total_amount"] = (valid["quantity"] * valid["unit_price"]).round(2)

    for optional_col in ["customer_name", "email", "country", "product_name", "category"]:
        if optional_col not in valid.columns:
            valid[optional_col] = ""
        else:
            valid[optional_col] = valid[optional_col].fillna("")

    raw_valid_count = len(valid)
    valid = valid.sort_values("order_date").drop_duplicates(subset=["order_item_id"], keep="last")

    clean_df = valid[OUTPUT_COLUMNS].reset_index(drop=True)
    metrics = {
        "input_rows": len(df),
        "quarantined_rows": len(quarantined),
        "deduped_rows": raw_valid_count - len(clean_df),
        "clean_rows": len(clean_df),
    }
    return clean_df, metrics
