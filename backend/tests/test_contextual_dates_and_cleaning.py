import pandas as pd
from app.main import clean_dataset, apply_imputation_strategy, demand_series, forecast

def test_contextual_mixed_date_parsing_and_identifier_preservation():
    df = pd.DataFrame({
        "SNO": [1, 2, 3, 4],
        "MRD No.": ["000123", "000124", "000125", "000126"],
        "D.O.A": ["4/1/2017", "01/04/2017", "4/2/2017", "02/04/2017"],
        "D.O.D": ["4/3/2017", "03/04/2017", "4/4/2017", "04/04/2017"],
        "month year": ["Apr-17"] * 4,
        "DURATION OF STAY": [3, 3, 3, 3],
        "SMOKING": [0, 1, 0, 1],
        "BNP": ["100", "EMPTY", "250", "300"],
    })
    clean, roles, report, quality = clean_dataset(df)
    assert roles["mrd_no"] == "id"
    assert clean["mrd_no"].tolist() == ["000123", "000124", "000125", "000126"]
    assert clean["d_o_a"].tolist() == ["2017-04-01"] * 2 + ["2017-04-02"] * 2
    assert clean["d_o_d"].tolist() == ["2017-04-03", "2017-04-03", "2017-04-04", "2017-04-04"]
    assert roles["bnp"] == "numeric"
    assert roles["smoking"] == "binary"
    assert pd.isna(clean.loc[1, "bnp"])

def test_imputation_is_opt_in_and_never_fills_ids_or_dates():
    df = pd.DataFrame({
        "customer_id": ["A", "B", "C"],
        "age": [20, None, 40],
        "city": ["Delhi", None, "Delhi"],
        "event_date": ["2025-01-01", None, "2025-01-03"],
    })
    clean, roles, report, quality = clean_dataset(df)
    preserved, _ = apply_imputation_strategy(clean, "preserve")
    assert preserved["age"].isna().sum() == 1
    filled, audit = apply_imputation_strategy(clean, "median_mode")
    assert filled["age"].isna().sum() == 0
    assert filled["city"].isna().sum() == 0
    assert filled["customer_id"].isna().sum() == 0
    assert filled["event_date"].isna().sum() == 1
    assert sum(x["filled"] for x in audit) == 2


def test_contiguous_monthly_history_can_forecast_as_record_count_proxy():
    dates = pd.date_range("2024-01-01", periods=24, freq="MS")
    repeated_dates = [date for date in dates for _ in range(2)]
    df = pd.DataFrame({"record_id": [f"R{i}" for i in range(len(repeated_dates))], "admission_date": pd.Series(repeated_dates).dt.strftime("%Y-%m-%d"), "ward": ["A"] * len(repeated_dates)})
    clean, roles, _, _ = clean_dataset(df)
    series, meta = demand_series(clean, roles)
    result = forecast(series, meta, 6)
    assert result["available"] is True
    assert result["historical_months"] == 24
    assert result["target_label"] == "Monthly admission count (record-count proxy)"
    assert len(result["forecast"]) == 6
    assert result["validation_observations"] >= 4
