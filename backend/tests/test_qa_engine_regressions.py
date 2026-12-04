import pandas as pd
import pytest
from app.qa_engine import execute_natural_language_query, fallback_parse_query, parse_query_with_llm


def test_count_query_works_without_numeric_columns():
    df = pd.DataFrame({"age_group": ["18-21", "22-26", "18-21"], "platform": ["A", "B", "A"], "record_id": [1, 2, 3]})
    plan = fallback_parse_query(df, "How many records by age group?")
    assert plan["metric_column"] is None
    assert plan["aggregation_func"] == "count"
    result = execute_natural_language_query(df, "How many records by age group?")
    assert result["table"]["rows"] == [{"age_group": "18-21", "record_count": 2}, {"age_group": "22-26", "record_count": 1}]


def test_mean_query_does_not_coerce_text_or_missing_metrics_to_zero():
    df = pd.DataFrame({"department": ["A", "B"], "empty_measure": [None, None]})
    with pytest.raises(ValueError, match="non-empty numeric measure"):
        execute_natural_language_query(df, "What is the average empty measure by department?")


def test_qa_fallback_does_not_pick_id_as_grouping_when_no_category_exists():
    df = pd.DataFrame({"record_id": [1, 2, 3], "amount": [10, 20, 30]})
    plan = fallback_parse_query(df, "What is average amount by group?")
    assert plan["groupby_column"] is None



def test_long_survey_header_alias_maps_age_group_question_correctly():
    df = pd.DataFrame({
        "what_is_your_age_group": ["18-21", "22-26", "18-21"],
        "what_type_of_food_do_you_order_most_frequently": ["Fast food", "Indian", "Chinese"],
        "record_id": [1, 2, 3],
    })
    result = execute_natural_language_query(df, "How many records by age group?")
    assert result["table"]["rows"] == [
        {"what_is_your_age_group": "18-21", "record_count": 2},
        {"what_is_your_age_group": "22-26", "record_count": 1},
    ]
