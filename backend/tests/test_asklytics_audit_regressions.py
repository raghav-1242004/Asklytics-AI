import pandas as pd
from app.main import clean_dataset, patterns, analysis_profile, infer_role, process


def test_unknown_literal_is_not_silently_converted_to_missing():
    df = pd.DataFrame({"delivery_problem": ["Unknown", "Late delivery", None]})
    clean, roles, _, quality = clean_dataset(df)
    assert clean["delivery_problem"].iloc[0] == "Unknown"
    assert pd.isna(clean["delivery_problem"].iloc[2])
    assert quality["missing_before"] == 1


def test_fully_empty_columns_remain_empty_and_missing_cells_are_counted():
    df = pd.DataFrame({"a": [1, 2, 3], "empty_x": [None]*3, "empty_y": [None]*3})
    clean, roles, _, quality = clean_dataset(df)
    assert clean["empty_x"].isna().all()
    assert clean["empty_y"].isna().all()
    assert quality["missing_cells"] == 6
    assert quality["rows_with_missing"] == 3
    assert set(quality["fully_empty_columns"]) == {"empty_x", "empty_y"}


def test_multi_select_semantics_and_individual_option_counts():
    df = pd.DataFrame({
        "food_type": ["Fast food, Indian", "Indian, Fast food", "Chinese", "Fast food"],
        "which_factor_is_most_important_when_choosing_a_restaurant": [
            "Food Quality, Price", "Price, Food Quality", "Delivery time", "Food Quality"
        ]
    })
    clean, roles, _, _ = clean_dataset(df)
    assert roles["food_type"] == "multi_select"
    assert roles["which_factor_is_most_important_when_choosing_a_restaurant"] == "multi_select"
    result = patterns(clean, roles)
    multi = [c for c in result["charts"] if c["title"].startswith("Individual selections")]
    assert len(multi) == 2
    food_chart = next(c for c in multi if c["title"].endswith("food_type"))
    values = {x["label"]: x["value"] for x in food_chart["data"]}
    assert values["Fast food"] == 3
    assert values["Indian"] == 2


def test_date_concentration_uses_valid_record_denominator_and_temporal_label():
    dates = ["2026-10-02"] * 940 + ["2026-09-06"] * 5 + ["2026-09-07"]
    df = pd.DataFrame({"timestamp": dates, "choice": ["A", "B"] * 473, "record_id": range(946)})
    clean, roles, _, _ = clean_dataset(df)
    result = patterns(clean, roles)
    temporal = next(x for x in result["patterns"] if x["type"] == "temporal_concentration")
    assert "940 of 946" in temporal["finding"]
    assert "99.4%" in temporal["finding"]
    assert "timestamp" not in {x["column"] for x in result["patterns"] if x["type"] == "category_distribution"}


def test_analysis_profile_distinguishes_ordinal_and_numeric_and_missing_cells():
    df = pd.DataFrame({"satisfaction_score": [1, 2, 3, 4, 5, None], "revenue": [10, 20, 30, 40, 50, 60], "empty": [None]*6})
    clean, roles, _, _ = clean_dataset(df)
    profile = analysis_profile(clean, roles)
    assert profile["overview"]["missing_cells"] == 7
    assert profile["overview"]["missing_rows"] == 6
    assert profile["overview"]["fully_empty_columns"] == 1
    assert any(x["column"] == "satisfaction_score" for x in profile["ordinal"])
    assert any(x["column"] == "revenue" for x in profile["numeric"])



def test_satisfaction_is_explained_as_ordinal_rating():
    from app.domain_classifier import analyze_dataset_domain_and_explain
    df = pd.DataFrame({"how_satisfied_are_you_with_service": [1, 2, 3, 4, 5] * 5})
    result = analyze_dataset_domain_and_explain(df, "survey.csv", force_provider="heuristic")
    card = result["column_dictionary"][0]
    assert card["field_classification"] == "Ordinal Rating / Likert Scale"
    assert "ordered rating" in card["description"]


def test_category_chart_percentages_use_all_nonempty_records():
    df = pd.DataFrame({"age_group": ["A"] * 50 + ["B"] * 30 + ["C"] * 20, "row_id": range(100)})
    clean, roles, _, _ = clean_dataset(df)
    result = patterns(clean, roles)
    chart = result["charts"][0]
    assert chart["denominator"] == 100
    assert chart["data"][0]["percent"] == 50.0



def test_unparseable_numeric_values_are_flagged_not_imputed():
    df = pd.DataFrame({"revenue": ["100", "not-a-number", "300"], "record_id": [1, 2, 3]})
    clean, roles, report, quality = clean_dataset(df)
    assert pd.isna(clean["revenue"].iloc[1])
    issue = next(x for x in quality["parse_issues"] if x["column"] == "revenue")
    assert issue["count"] == 1
    assert any("unparseable values" in action for item in report if item["column"] == "revenue" for action in item["actions"])



def test_confidence_is_evidence_based_and_empty_field_is_zero():
    from app.domain_classifier import analyze_dataset_domain_and_explain
    df = pd.DataFrame({"age_group": ["18-21", "22-26", "18-21"], "empty_field": [None, None, None]})
    result = analyze_dataset_domain_and_explain(df, "survey.csv", force_provider="heuristic")
    cards = {x["column_name"]: x for x in result["column_dictionary"]}
    assert cards["empty_field"]["ai_confidence"] == 0
    assert cards["age_group"]["confidence_evidence"]["observed_coverage_pct"] == 100
    assert "not a probability" in result["confidence_method"]["description"]



def test_csv_delimiter_detection_supports_semicolon_and_tab():
    from app.main import read_uploaded_dataset
    semicolon = read_uploaded_dataset(b"name;score\nA;10\nB;20", "sample.csv")
    tabbed = read_uploaded_dataset(b"name\tscore\nA\t10\nB\t20", "sample.tsv")
    assert list(semicolon.columns) == ["name", "score"]
    assert list(tabbed.columns) == ["name", "score"]
    assert semicolon["score"].tolist() == [10, 20]
    assert tabbed["score"].tolist() == [10, 20]



def test_admission_source_is_not_mistaken_for_a_date():
    from app.main import infer_role
    assert infer_role("admission_source", pd.Series(["Online", "Referral", "Walk-in"]))[0] != "date"
    assert infer_role("admission_date", pd.Series(["2025-01-01", "2025-01-02"]))[0] == "date"
