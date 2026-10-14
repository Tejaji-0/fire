import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/buffered_control_sensitivity_v1"


class BufferedControlSensitivityV1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
        cls.selection = json.loads((OUTPUT / "selection_frozen_before_outer.json").read_text(encoding="utf-8"))
        cls.split = json.loads((OUTPUT / "split_audit.json").read_text(encoding="utf-8"))

    def test_label_sensitivity_is_separate_and_common_anchor(self):
        canonical = pd.read_csv(OUTPUT / "canonical_cohort.csv", low_memory=False)
        buffered = pd.read_csv(OUTPUT / "buffered_cohort.csv", low_memory=False)
        self.assertEqual(set(canonical.event_id), set(buffered.event_id))
        self.assertEqual(canonical.event_id.nunique(), 170)
        for frame in (canonical, buffered):
            support = frame.groupby("event_id").label.agg(["size", "sum"])
            self.assertTrue(support["size"].eq(3).all())
            self.assertTrue(support["sum"].eq(1).all())
        audit = self.report["label_audit"]
        self.assertEqual(audit["canonical_controls_with_future_3x3_detection"], 95)
        self.assertEqual(audit["buffered_controls_with_future_3x3_detection"], 0)
        self.assertGreaterEqual(audit["buffered_minimum_chebyshev_cells"], 2)
        self.assertEqual(audit["positive_horizon_invalid_rows"], 0)

    def test_chronological_group_and_scene_isolation(self):
        self.assertTrue(self.split["chronological_gap_valid"])
        self.assertEqual(self.split["dependency_group_overlap"], 0)
        self.assertEqual(self.split["scene_overlap"], 0)
        self.assertEqual(self.split["latest_train_target_end"], "2023-09-30")
        self.assertEqual(self.split["earliest_evaluation_issue"], "2023-10-01")
        self.assertEqual(self.split["evaluation_positive_events"], 58)
        self.assertGreaterEqual(min(fold["check_positive_events"] for fold in self.split["rolling_folds"]), 5)
        self.assertTrue(all(fold["group_overlap"] == 0 for fold in self.split["rolling_folds"]))

    def test_selection_and_thresholds_are_frozen(self):
        self.assertTrue(self.selection["frozen_before_outer_scoring"])
        self.assertFalse(self.selection["outer_labels_used"])
        self.assertFalse(self.selection["acceptance_evaluated"])
        predictions = pd.read_csv(OUTPUT / "chronological_outer_predictions.csv", low_memory=False)
        for (cohort, candidate), rows in predictions.groupby(["cohort", "candidate"]):
            expected = self.selection["thresholds"][cohort][candidate]
            self.assertAlmostEqual(rows.threshold.iloc[0], expected, places=15)
            self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())

    def test_saved_confusions_and_metrics_reproduce(self):
        predictions = pd.read_csv(OUTPUT / "chronological_outer_predictions.csv", low_memory=False)
        for (cohort, candidate), rows in predictions.groupby(["cohort", "candidate"]):
            reported = self.report["chronological_outer"][cohort][candidate]
            tn, fp, fn, tp = confusion_matrix(rows.label, rows.predicted, labels=[0, 1]).ravel()
            self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [reported["tn"], reported["fp"], reported["fn"], reported["tp"]])
            self.assertAlmostEqual(precision_score(rows.label, rows.predicted), reported["precision"], places=15)
            self.assertAlmostEqual(recall_score(rows.label, rows.predicted), reported["recall"], places=15)
            self.assertFalse(reported["joint_90"])

    def test_predeclared_hypothesis_is_not_supported(self):
        result = self.report["falsification"]
        self.assertEqual(result["primary_model"], "combined_pca_logistic")
        self.assertFalse(result["all_predeclared_conditions_hold"])
        self.assertLess(result["outer_average_precision_improvement"], 0.05)
        self.assertLess(result["outer_precision_improvement"], 0.10)
        self.assertFalse(self.report["any_joint_90_event_enriched"])

    def test_portfolio_and_calibration_are_bounded(self):
        expected = {
            "climatology", "weather_context_logistic", "weather_context_hgb_early_stop",
            "spectral_pca_logistic", "combined_pca_logistic",
        }
        self.assertEqual(set(self.report["rolling_oof"]["buffered"]), expected)
        self.assertEqual(set(self.report["chronological_outer"]["buffered"]), expected)
        for cohort, calibration in self.report["calibration_diagnostic"].items():
            self.assertAlmostEqual(calibration["outer_average_precision_raw"], calibration["outer_average_precision_calibrated"], places=15)
            self.assertIn("excluded from model selection", calibration["method"])

    def test_firewalls_and_manifest(self):
        self.assertFalse(self.report["operationally_ready"])
        self.assertFalse(self.report["acceptance_evaluated"])
        self.assertFalse(self.report["south_africa_reused"])
        self.assertFalse(self.report["dataset_v2_partial_rows_used"])
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["operationally_ready"])
        self.assertFalse(manifest["acceptance_evaluated"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(), expected)

    def test_independent_metric_reproduction(self):
        audit = json.loads((OUTPUT / "reproduction_audit.json").read_text(encoding="utf-8"))
        matrices = pd.read_csv(OUTPUT / "confusion_matrices.csv")
        self.assertEqual(audit["cases"], 10)
        self.assertEqual(len(matrices), 10)
        self.assertLessEqual(audit["maximum_metric_absolute_difference"], 3e-17)
        self.assertTrue(audit["all_threshold_decisions_reproduce"])
        self.assertFalse(audit["any_joint_90"])
        self.assertFalse(audit["models_trained"])


if __name__ == "__main__":
    unittest.main()