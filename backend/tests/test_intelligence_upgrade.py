import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.domain_classifier import analyze_dataset_domain_and_explain
from app.main import patterns, demand_series, forecast, clean_dataset


def test_column_dictionary_uses_distinct_field_semantics_and_flags_empty_fields():
    df = pd.DataFrame({
        "student_id": ["S1", "S2", "S3", "S4"],
        "gender": ["Female", "Male", "Female", "Other"],
        "performance_level": ["Good", "Excellent", "Average", "Poor"],
        "fees_paid": [1200, 1500, 900, 1100],
        "admission_source": [None, None, None, None],
        "attendance_percentage": [70, 85, 92, 60],
        "date_of_birth": ["2001-01-01", "2002-02-02", "2000-03-03", "2003-04-04"],
    })
    result = analyze_dataset_domain_and_explain(df, "students.csv", force_provider="heuristic")
    cards = {item["column_name"]: item for item in result["column_dictionary"]}
    assert cards["gender"]["field_classification"] == "Demographic Category"
    assert cards["performance_level"]["field_classification"] == "Category / Group"
    assert cards["fees_paid"]["field_classification"] == "Financial Measure"
    assert cards["admission_source"]["field_classification"] == "Empty / No Observed Values"
    assert cards["date_of_birth"]["field_classification"] == "Date of Birth"
    descriptions = [cards[k]["description"] for k in ("gender", "performance_level", "fees_paid", "date_of_birth")]
    assert len(set(descriptions)) == len(descriptions)


def test_patterns_include_category_numeric_relationship_and_date_trend():
    dates = pd.date_range("2023-01-01", periods=36, freq="MS")
    demand = np.arange(36, dtype=float) * 10 + 100
    df = pd.DataFrame({
        "order_date": dates,
        "orders": demand,
        "revenue": demand * 25,
        "region": ["North", "South", "West"] * 12,
    })
    clean, roles, _, _ = clean_dataset(df)
    result = patterns(clean, roles)
    types = {item["type"] for item in result["patterns"]}
    assert "category_distribution" in types
    assert "relationship" in types
    assert "time_trend" in types
    assert result["pattern_count"] >= 3
    assert result["charts"]


def test_forecasting_returns_validation_and_future_periods():
    dates = pd.date_range("2022-01-01", periods=48, freq="MS")
    df = pd.DataFrame({"order_date": dates, "orders": [100 + i * 3 + (i % 12) * 5 for i in range(48)]})
    clean, roles, _, _ = clean_dataset(df)
    series, meta = demand_series(clean, roles)
    result = forecast(series, meta, horizon=6)
    assert result["available"] is True
    assert len(result["forecast"]) == 6
    assert result["validation_mae"] >= 0
    assert result["validation_rmse"] >= 0
    assert result["model_selected"]
    assert "selection_note" in result


def test_repeated_llm_column_narratives_are_replaced_with_field_specific_fallback(monkeypatch):
    from app import domain_classifier as dc

    monkeypatch.setitem(dc.AI_CONFIG, "openai_api_key", "sk-" + "x" * 40)
    monkeypatch.setitem(dc.AI_CONFIG, "openai_model", "gpt-4o-mini")
    monkeypatch.setattr(dc, "call_openai_api", lambda *args, **kwargs: {
        "primary_domain": "General Business Operations",
        "column_dictionary": [
            {"column_name": "age", "description": "This column stores useful information.", "business_value": "This column stores useful information."},
            {"column_name": "email", "description": "This column stores useful information.", "business_value": "This column stores useful information."},
        ]
    })
    result = dc.analyze_dataset_domain_and_explain(
        pd.DataFrame({"age": [21, 25, 30], "email": ["a@example.com", "b@example.com", "c@example.com"]}),
        "people.csv", force_provider="openai"
    )
    cards = {item["column_name"]: item for item in result["column_dictionary"]}
    assert cards["age"]["description"] != cards["email"]["description"]
    assert "Repeated generic AI wording" not in cards["age"]["reasoning_evidence"]
    assert "age" in cards["age"]["reasoning_evidence"].lower()
