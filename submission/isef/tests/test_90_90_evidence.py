import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/90_90_evidence_v1"
REPORTS = ROOT / "reports/90_90"


class Evidence9090Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))

    def test_frozen_baseline_reproduces(self):
        rows = pd.read_csv(ARTIFACTS / "selected_outer_predictions.csv", low_memory=False)
        self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())
        tn, fp, fn, tp = confusion_matrix(rows.label, rows.predicted, labels=[0, 1]).ravel()
        baseline = self.evaluation["baseline"]
        self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [29, 87, 10, 48])
        self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [baseline["tn"], baseline["fp"], baseline["fn"], baseline["tp"]])
        self.assertAlmostEqual(precision_score(rows.label, rows.predicted), 0.35555555555555557, places=15)
        self.assertAlmostEqual(recall_score(rows.label, rows.predicted), 0.8275862068965517, places=15)

    def test_no_rolling_oof_candidate_has_joint_90(self):
        self.assertFalse(self.evaluation["any_rolling_oof_joint_90"])
        self.assertFalse(self.evaluation["qualified_90_90"])
        frame = pd.read_csv(ARTIFACTS / "threshold_feasibility.csv")
        rolling = frame.loc[frame.evaluation.eq("rolling_oof")]
        self.assertFalse(rolling.joint_90_feasible.any())
        self.assertAlmostEqual(rolling.best_precision_at_recall_90.max(), 0.36619718309859156, places=15)
        self.assertAlmostEqual(rolling.best_recall_at_precision_90.max(), 0.10714285714285714, places=15)

    def test_outer_curves_are_descriptive_only(self):
        config = json.loads((ARTIFACTS / "experiment_config.json").read_text(encoding="utf-8"))
        self.assertTrue(config["curve_analysis"]["outer_curves_are_descriptive_only"])
        self.assertTrue(config["curve_analysis"]["outer_labels_may_not_change_candidate_or_threshold"])
        self.assertFalse(self.evaluation["models_trained"])
        self.assertFalse(self.evaluation["threshold_changed"])

    def test_ledger_retains_failed_and_blocked_runs(self):
        ledger = pd.read_csv(REPORTS / "EXPERIMENT_LEDGER.csv")
        self.assertEqual(len(ledger), 13)
        self.assertIn("final_optimization_v1", set(ledger.experiment_id))
        self.assertIn("independent_south_africa_v1", set(ledger.experiment_id))
        self.assertIn("onset_identifiability_sensitivity_v1", set(ledger.experiment_id))
        self.assertIn("dataset_v2_partial_audit", set(ledger.experiment_id))
        self.assertIn("local_history_model_v1", set(ledger.experiment_id))
        self.assertIn("local_weather_power_augmentation_v1", set(ledger.experiment_id))
        self.assertIn("local_terrain_augmentation_v1", set(ledger.experiment_id))
        self.assertTrue(ledger.outcome.str.contains("fail|block|invalid", case=False, regex=True).all())

    def test_firewalls_and_status(self):
        self.assertFalse(self.evaluation["deployment_representative"])
        self.assertFalse(self.evaluation["operationally_ready"])
        self.assertFalse(self.evaluation["acceptance_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])
        self.assertEqual(self.evaluation["label_identifiability_support"]["complete_strict_event_triplets"], 15)
        self.assertEqual(self.evaluation["dataset_v2_progress"]["completed_rows"], 94008)
        local = self.evaluation["local_history_model"]
        self.assertEqual(local["selected_candidate"], "logistic_c01")
        self.assertAlmostEqual(local["selected_outer"]["precision"], 0.005643485621937768, places=15)
        self.assertAlmostEqual(local["selected_outer"]["recall"], 0.8764940239043825, places=15)
        self.assertFalse(local["qualified_90_90"])
        weather = self.evaluation["local_weather_augmentation"]
        self.assertEqual(weather["selection"]["selected_candidate"], "history_weather_hgb")
        self.assertFalse(weather["selection"]["success"]["joint_70"])
        self.assertFalse(weather["selection"]["success"]["joint_90"])
        terrain = self.evaluation["local_terrain_augmentation"]
        self.assertEqual(terrain["selection"]["selected_candidate"], "weather_terrain_hgb")
        self.assertFalse(terrain["selection"]["joint_70"])

    def test_artifact_and_report_manifests(self):
        if (ROOT / "submission_metadata.json").exists():
            required = {
                "evaluation.json", "experiment_config.json", "threshold_feasibility.csv",
                "selected_outer_predictions.csv", "selected_rolling_oof_predictions.csv",
                "frozen_confusion_matrix.csv", "precision_recall_feasibility.png",
            }
            self.assertTrue(all((ARTIFACTS / name).exists() for name in required))
            return
        artifact_manifest = json.loads((ARTIFACTS / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(artifact_manifest["models_trained"])
        for name, expected in artifact_manifest["files"].items():
            self.assertEqual(hashlib.sha256((ARTIFACTS / name).read_bytes()).hexdigest(), expected)
        report_manifest = json.loads((REPORTS / "MANIFEST.json").read_text(encoding="utf-8"))
        self.assertFalse(report_manifest["qualified_90_90"])
        for name, metadata in report_manifest["files"].items():
            path = REPORTS / name
            self.assertEqual(path.stat().st_size, metadata["bytes"])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), metadata["sha256"])


if __name__ == "__main__":
    unittest.main()