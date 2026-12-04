from pathlib import Path
import pandas as pd
from app.main import clean_dataset, demand_series, forecast

ROOT=Path(__file__).resolve().parents[2]

def test_education_semantics_and_gapped_history_is_not_zero_filled():
    df=pd.read_csv(ROOT/"sample_data/education_10k_problematic.csv")
    clean,roles,report,quality=clean_dataset(df)
    assert roles["assignments_submitted"]=="academic_metric"
    assert roles["admission_date"]=="date"
    assert roles["student_id"]=="id"
    series,meta=demand_series(clean,roles)
    assert meta["mode"]=="proxy_record_count"
    assert "assignments_submitted" not in meta["target_column"]
    assert len(series)>=12
    fc=forecast(series,meta,6)
    # A month absent from the extract must not silently become a zero-demand month.
    assert fc["available"] is False
    assert fc["reason_code"] == "gapped_monthly_history"

def test_columns_are_not_shifted():
    df=pd.read_csv(ROOT/"sample_data/education_10k_problematic.csv")
    clean,roles,report,quality=clean_dataset(df)
    assert list(df.columns) == list(pd.read_csv(ROOT/"sample_data/education_10k_problematic.csv").columns)
    assert "assignments_submitted" in clean.columns
