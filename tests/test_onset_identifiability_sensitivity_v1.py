import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/onset_identifiability_sensitivity_v1"


class OnsetIdentifiabilitySensitivityV1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((OUTPUT / "experiment_config.json").read_text(encoding="utf-8"))
        cls.evaluation = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
        cls.forensic = json.loads((OUTPUT / "forensic_audit.json").read_text(encoding="utf-8"))

    def test_preregistration_and_frozen_threshold(self):
        self.assertTrue(self.config["preregistered_before_outcome_query"])
        predictions = pd.read_csv(OUTPUT / "frozen_prediction_sensitivity.csv", low_memory=False)
        expected = self.config["allowed_inputs"]["frozen_threshold"]
        self.assertTrue(predictions.threshold.sub(expected).abs().le(1e-15).all())
        self.assertTrue(((predictions.score >= predictions.threshold) == predictions.predicted).all())
        self.assertFalse(self.forensic["threshold_changed"])

    def test_strict_support_gate_fails_closed(self):
        self.assertEqual(self.evaluation["status"], "insufficient_support")
        self.assertEqual(self.evaluation["strict_positive_events"], 15)
        self.assertEqual(self.evaluation["strict_dependency_groups"], 11)
        self.assertEqual(self.evaluation["support_gate"]["minimum_positive_events"], 20)
        self.assertFalse(self.forensic["hypothesis_result"]["performance_effect_evaluable"])
        self.assertFalse((OUTPUT / "precision_recall_curves.csv").exists())
        self.assertFalse((OUTPUT / "confusion_matrices.csv").exists())
        withheld = json.loads((OUTPUT / "withheld_performance_artifacts.json").read_text(encoding="utf-8"))
        self.assertIn("withheld", withheld["precision_recall_curve"])

    def test_label_timing_support_counts(self):
        support = self.forensic["support"]
        self.assertEqual(support["outer_positive_events"], 58)
        self.assertEqual(support["positive_zero_day_or_invalid_lead"], 13)
        self.assertEqual(support["positive_prior_radius2_activity_90d"], 33)
        self.assertEqual(support["positive_failing_both"], 8)
        self.assertEqual(support["positive_rows_passing_both"], 20)
        self.assertEqual(support["control_rows_with_prior_radius2_activity_90d"], 51)
        self.assertEqual(support["complete_strict_event_triplets"], 15)
        flow = pd.read_csv(OUTPUT / "support_flow.csv")
        self.assertEqual(flow.iloc[-1].events, 15)

    def test_target_is_not_claimed_as_verified_wildfire_onset(self):
        finding = self.forensic["target_definition_finding"]
        self.assertFalse(finding["verified_new_wildfire_onset"])
        self.assertTrue(self.forensic["hypothesis_result"]["outcome_label_identifiability_is_a_primary_bottleneck"])
        self.assertIn("not confirmed non-fire", self.forensic["negative_interpretation"])

    def test_no_training_or_held_out_access(self):
        self.assertFalse(self.forensic["models_trained"])
        self.assertFalse(self.forensic["operationally_ready"])
        self.assertFalse(self.forensic["acceptance_evaluated"])
        self.assertFalse(self.forensic["south_africa_reused"])
        self.assertFalse(self.forensic["dataset_v2_partial_rows_used"])
        self.assertEqual(list(OUTPUT.glob("*.joblib")), [])

    def test_manifest_hashes_reproduce(self):
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["models_trained"])
        self.assertFalse(manifest["acceptance_evaluated"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()