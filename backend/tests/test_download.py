import unittest
import io
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from app.main import (
    app,
    ACTIVE_DATASET,
    download_clean_get,
    download_clean_post,
    download_report,
    _load_and_process_sample
)

class TestDownloadEndpoints(unittest.TestCase):
    def setUp(self):
        # Seed an in-memory dataset
        df = pd.DataFrame({
            "patient_id": ["PT-1", "PT-2"],
            "patient_age": [45, 52],
            "systolic_bp": [120, 135],
            "diagnosis": ["Checkup", "Hypertension"]
        })
        ACTIVE_DATASET["df"] = df
        ACTIVE_DATASET["name"] = "my_custom_vitals.csv"
        ACTIVE_DATASET["domain_analysis"] = {
            "primary_domain": "Healthcare",
            "domain_icon": "🏥",
            "confidence_score": 95,
            "sub_domain": "Patient Vitals",
            "executive_summary": "Test summary",
            "practical_applications": ["Monitor patients"],
            "dataset_purpose": {"summary": "Health tracking", "target_audience": "Clinicians"},
            "column_dictionary": [
                {
                    "column_name": "patient_id",
                    "display_name": "Patient ID",
                    "simple_type": "Unique Code / ID",
                    "description": "Unique code",
                    "business_value": "Identifiers",
                    "how_to_use": "Lookup",
                    "sample_values": ["PT-1"]
                }
            ]
        }

    def test_download_clean_get(self):
        resp = download_clean_get()
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Disposition", resp.headers)
        self.assertIn("cleaned_my_custom_vitals.csv", resp.headers["Content-Disposition"])
        self.assertEqual(resp.media_type, "text/csv; charset=utf-8")

    def test_download_report_get(self):
        resp = download_report()
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Disposition", resp.headers)
        self.assertIn("AI_Report_my_custom_vitals.txt", resp.headers["Content-Disposition"])
        self.assertEqual(resp.media_type, "text/plain; charset=utf-8")

if __name__ == "__main__":
    unittest.main()
