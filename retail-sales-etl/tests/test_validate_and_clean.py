from pathlib import Path
from src.validate_and_clean import validate_and_clean


def test_validate_quarantine_and_dedup(tmp_path: Path):
    raw_csv = tmp_path / "sales.csv"
    raw_csv.write_text(
        "order_item_id,order_id,customer_id,customer_name,email,country,product_id,product_name,category,order_date,quantity,unit_price,total_amount\n"
        "OI-1,O-1,C-1,Alice,a@test.com,India,P-1,Mouse,Tech,2026-11-01,2,500.00,1000.00\n"
        "OI-1,O-1,C-1,Alice,a@test.com,India,P-1,Mouse,Tech,2026-11-02,2,500.00,1000.00\n"
        ",O-2,C-2,Bob,b@test.com,India,P-2,Keyboard,Tech,2026-11-02,1,1500.00,1500.00\n"
        "OI-3,O-3,C-3,Cara,c@test.com,India,P-2,Keyboard,Tech,2026-11-02,0,1500.00,0.00\n",
        encoding="utf-8",
    )

    quarantine_dir = tmp_path / "quarantine"
    clean_df, metrics = validate_and_clean(raw_csv, quarantine_dir)

    assert metrics["input_rows"] == 4
    assert metrics["quarantined_rows"] == 2
    assert metrics["deduped_rows"] == 1
    assert metrics["clean_rows"] == 1
    assert len(clean_df) == 1
    assert str(clean_df.loc[0, "order_date"]) == "2026-11-02"
    assert (quarantine_dir / "quarantine_sales.csv").exists()
