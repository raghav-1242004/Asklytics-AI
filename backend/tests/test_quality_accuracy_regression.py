import pandas as pd
from app.main import clean_dataset, infer_role, outlier_scan

def test_blank_cells_and_column_metrics_are_consistent():
    raw = pd.DataFrame({"Choice Frequency":["Often","Never","Often"," "],
                        "Satisfaction Score":[5,4,3,5],
                        "Record Timestamp":["2025-01-01","2025-01-01","2025-01-02","2025-01-03"]})
    cleaned, roles, report, q = clean_dataset(raw)
    assert q["original_rows"] == 4
    assert q["cleaned_rows"] + q["duplicates_removed"] == q["original_rows"]
    assert q["column_quality"][0]["missing"] == 1
    assert roles["choice_frequency"] == "category"
    assert roles["satisfaction_score"] == "rating"
    assert q["duplicate_method"].startswith("Exact full-row duplicates")
    assert q["quality_dimensions"]["completeness"] < 100

def test_bounded_survey_scale_not_flagged_as_outlier():
    df = pd.DataFrame({"satisfaction_score":[1,2,3,4,5]*10})
    assert "satisfaction_score" not in outlier_scan(df)

def test_low_cardinality_survey_column_not_currency_or_rating():
    s = pd.Series(["Daily","Weekly","Monthly","Daily"]*10)
    assert infer_role("survey_frequency", s)[0] == "category"
