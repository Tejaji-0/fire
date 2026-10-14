import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


class DatasetV2FallbackTests(unittest.TestCase):
    def test_incomplete_report_cannot_claim_model_or_acceptance(self):
        metrics = json.loads((ROOT / "FINAL_METRICS_V2.json").read_text(encoding="utf-8"))
        self.assertEqual(metrics["status"], "feature_extraction_incomplete")
        self.assertFalse(metrics["model_trained"])
        self.assertFalse(metrics["development_evaluated"])
        self.assertFalse(metrics["acceptance_evaluated"])
        self.assertFalse(metrics["achieved_90_90"])
        self.assertFalse(metrics["confusion_matrix_available"])

    def test_completed_row_count_matches_checkpoints_and_is_partial(self):
        metrics = json.loads((ROOT / "FINAL_METRICS_V2.json").read_text(encoding="utf-8"))
        rows = 0
        for path in (ROOT / "data/processed/dataset_v2/checkpoints").glob("*.json"):
            rows += int(json.loads(path.read_text(encoding="utf-8"))["rows"])
        self.assertLess(rows, 600000)
        self.assertGreaterEqual(rows, metrics["extraction"]["completed_rows"])

    def test_label_audit_has_natural_sampling_and_acceptance_seal(self):
        metrics = json.loads((ROOT / "FINAL_METRICS_V2.json").read_text(encoding="utf-8"))
        audit = metrics["label_only_audit"]
        self.assertEqual(audit["total"]["sampled_rows"], 600000)
        self.assertGreater(audit["total"]["unique_positive_incidents"], 100)
        self.assertFalse(audit["acceptance_file_opened"])
        self.assertFalse(metrics["acceptance_seal"]["records_opened_by_development"])


if __name__ == "__main__":
    unittest.main()
