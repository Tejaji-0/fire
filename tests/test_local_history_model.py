import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed/local_history_v1"
ARTIFACTS = ROOT / "artifacts/local_history_model_v1"


class LocalHistoryModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort_manifest = json.loads((PROCESSED / "manifest.json").read_text(encoding="utf-8"))
        cls.selection = json.loads((ARTIFACTS / "selection_frozen_before_2023.json").read_text(encoding="utf-8"))
        cls.evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))

    def test_complete_natural_prevalence_support(self):
        years = self.cohort_manifest["years"]
        self.assertEqual(sum(value["rows"] for value in years.values()), 529943)
        self.assertEqual(sum(value["positives"] for value in years.values()), 1419)
        self.assertEqual(years["2023"]["rows"], 88129)
        self.assertEqual(years["2023"]["positives"], 251)
        self.assertFalse(self.cohort_manifest["earth_engine_used"])
        self.assertFalse(self.cohort_manifest["acceptance_accessed"])

    def test_signed_dataset_v2_inputs_unchanged(self):
        expected = {
            "config/dataset_v2.json": "7c6d8da038db8cea5974ec858de9b136929fd9fedd575b006e5ea19e2ea1818d",
            "data/raw/dataset_v2/source_manifest.json": "9f20ebca98bc98d1d6aee6b7601c1fac6639f71fde1ed2606cdb5c55c9e5ec4e",
            "data/processed/dataset_v2/frozen/sampling_manifest.json": "a8d39abd08739bf5b006b0b9a30e25d54897d529b762a51afdc8b048e205bfed",
        }
        self.assertEqual(self.cohort_manifest["protected_dataset_v2_hashes"], expected)
        if (ROOT / "submission_metadata.json").exists():
            return
        for relative, digest in expected.items():
            self.assertEqual(hashlib.sha256((ROOT / relative).read_bytes()).hexdigest(), digest)

    def test_temporal_selection_is_frozen(self):
        self.assertTrue(self.selection["frozen_before_2023_evaluation"])
        self.assertFalse(self.selection["evaluation_2023_labels_used"])
        self.assertEqual(self.selection["selected_candidate"], "logistic_c01")
        self.assertAlmostEqual(self.selection["thresholds"]["logistic_c01"], 0.001637182383424512, places=18)
        self.assertEqual(set(pd.read_csv(ARTIFACTS / "selected_temporal_oof_predictions.csv.gz", usecols=["year"]).year.unique()), {2021, 2022})

    def test_features_are_causal_and_label_free(self):
        features = self.selection["feature_columns"]["numeric"] + self.selection["feature_columns"]["categorical"]
        forbidden = {"label", "sample_id", "outcome_incident_ids", "issue_date", "year"}
        self.assertFalse(forbidden & set(features))
        self.assertTrue(all("count_d31_90" in name or "count_d91_365" in name or "count_d366_1095" in name or "days_since_last_before_quiet" in name or name in {"longitude", "latitude", "day_of_year_sin", "day_of_year_cos", "month_sin", "month_cos", "state"} for name in features))

    def test_selected_outer_metrics_reproduce(self):
        rows = pd.read_csv(ARTIFACTS / "selected_outer_2023_predictions.csv.gz", low_memory=False)
        self.assertEqual(set(rows.year.unique()), {2023})
        self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())
        tn, fp, fn, tp = confusion_matrix(rows.label, rows.predicted, labels=[0, 1]).ravel()
        report = self.evaluation["selected_outer"]
        self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [49115, 38763, 31, 220])
        self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [report["tn"], report["fp"], report["fn"], report["tp"]])
        self.assertAlmostEqual(precision_score(rows.label, rows.predicted), report["precision"], places=15)
        self.assertAlmostEqual(recall_score(rows.label, rows.predicted), report["recall"], places=15)

    def test_no_joint_90_and_firewalls(self):
        self.assertFalse(self.evaluation["qualified_90_90"])
        self.assertFalse(self.evaluation["operationally_ready"])
        self.assertFalse(self.evaluation["acceptance_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])
        self.assertFalse(self.evaluation["earth_engine_used"])
        self.assertGreaterEqual(self.evaluation["selected_outer"]["unique_positive_incidents"], 100)

    def test_artifact_manifest(self):
        if (ROOT / "submission_metadata.json").exists():
            required = {
                "evaluation.json", "selection_frozen_before_2023.json", "model_comparison.csv",
                "confusion_matrices.csv", "selected_temporal_oof_predictions.csv.gz",
                "selected_outer_2023_predictions.csv.gz", "logistic_c01.joblib",
                "selected_sigmoid_calibrator.joblib", "reproduction_audit.json",
            }
            self.assertTrue(all((ARTIFACTS / name).exists() for name in required))
            return
        manifest = json.loads((ARTIFACTS / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["operationally_ready"])
        for name, digest in manifest["files"].items():
            self.assertEqual(hashlib.sha256((ARTIFACTS / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()