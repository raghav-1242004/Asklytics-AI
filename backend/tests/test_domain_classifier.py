import unittest
import os
import sys
import io
import pandas as pd

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.domain_classifier import (
    analyze_dataset_domain_and_explain,
    heuristic_classify_dataset,
    summarize_dataframe_for_ai,
    get_ai_config,
    update_ai_config
)
from app.sample_store import IN_MEMORY_SAMPLES
from app.main import app, sample_healthcare, sample_finance, sample_agriculture, sample_hr, sample_wildlife

class TestDomainClassifier(unittest.TestCase):

    def test_healthcare_domain_detection(self):
        csv_data = IN_MEMORY_SAMPLES["healthcare"]["csv"]
        df = pd.read_csv(io.StringIO(csv_data))
        res = analyze_dataset_domain_and_explain(df, "healthcare_patient_vitals.csv", force_provider="heuristic")
        self.assertEqual(res["primary_domain"], "Healthcare")
        self.assertGreaterEqual(res["confidence_score"], 80)
        self.assertFalse(res["is_uncertain"])
        self.assertIn("patient_id", [c["column_name"] for c in res["column_dictionary"]])
        self.assertIn("systolic_bp", [c["column_name"] for c in res["column_dictionary"]])

    def test_finance_domain_detection(self):
        csv_data = IN_MEMORY_SAMPLES["finance"]["csv"]
        df = pd.read_csv(io.StringIO(csv_data))
        res = analyze_dataset_domain_and_explain(df, "finance_loan_portfolio.csv", force_provider="heuristic")
        self.assertEqual(res["primary_domain"], "Finance")
        self.assertGreaterEqual(res["confidence_score"], 80)
        self.assertFalse(res["is_uncertain"])

    def test_agriculture_domain_detection(self):
        csv_data = IN_MEMORY_SAMPLES["agriculture"]["csv"]
        df = pd.read_csv(io.StringIO(csv_data))
        res = analyze_dataset_domain_and_explain(df, "agriculture_crop_harvest.csv", force_provider="heuristic")
        self.assertIn("Agriculture", res["primary_domain"])
        self.assertGreaterEqual(res["confidence_score"], 80)

    def test_hr_domain_detection(self):
        csv_data = IN_MEMORY_SAMPLES["hr"]["csv"]
        df = pd.read_csv(io.StringIO(csv_data))
        res = analyze_dataset_domain_and_explain(df, "hr_employee_attrition.csv", force_provider="heuristic")
        self.assertEqual(res["primary_domain"], "Human Resources (HR)")
        self.assertGreaterEqual(res["confidence_score"], 80)

    def test_uncertain_and_candidate_suggestions(self):
        df = pd.DataFrame({
            "code_x": [101, 102, 103],
            "var_1": [1.5, 2.5, 3.5],
            "label_y": ["Alpha", "Beta", "Gamma"]
        })
        res = analyze_dataset_domain_and_explain(df, "abstract_matrix.csv", force_provider="heuristic")
        self.assertTrue(res["is_uncertain"])
        self.assertLess(res["confidence_score"], 60)
        self.assertGreaterEqual(len(res["candidate_categories"]), 2)
        for cand in res["candidate_categories"]:
            self.assertIn("category", cand)
            self.assertIn("probability_percent", cand)

    def test_column_dictionary_completeness(self):
        df = pd.DataFrame({
            "patient_age": [25, 45, 65],
            "admission_date": ["2026-01-01", "2026-01-02", "2026-01-03"],
            "treatment_cost": [1200.5, 3400.0, 560.25],
            "diagnosis_code": ["D-01", "D-02", "D-03"]
        })
        res = analyze_dataset_domain_and_explain(df, "test.csv", force_provider="heuristic")
        cols = {c["column_name"]: c for c in res["column_dictionary"]}
        self.assertIn("patient_age", cols)
        self.assertIn("admission_date", cols)
        self.assertIn("treatment_cost", cols)
        self.assertIn("diagnosis_code", cols)
        self.assertEqual(cols["treatment_cost"]["simple_type"], "Money / Currency")
        self.assertEqual(cols["admission_date"]["simple_type"], "Calendar Date")

    def test_ai_config_api(self):
        initial = get_ai_config()
        self.assertIn("has_openai_key", initial)
        self.assertIn("active_provider", initial)

        update_ai_config(openai_model="gpt-4o", provider="heuristic")
        updated = get_ai_config()
        self.assertEqual(updated["openai_model"], "gpt-4o")
        self.assertEqual(updated["provider"], "heuristic")

    def test_sample_route_handlers(self):
        res_health = sample_healthcare()
        self.assertEqual(res_health["domain_analysis"]["primary_domain"], "Healthcare")
        self.assertIn("patient_id", res_health["roles"])

        res_fin = sample_finance()
        self.assertEqual(res_fin["domain_analysis"]["primary_domain"], "Finance")

        res_agri = sample_agriculture()
        self.assertIn("Agriculture", res_agri["domain_analysis"]["primary_domain"])

if __name__ == "__main__":
    unittest.main()
