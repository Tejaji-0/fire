import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/existing_data_alternatives_v2"


class ExistingDataDiagnosticsV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evaluation = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
        cls.analysis = json.loads((OUTPUT / "error_analysis.json").read_text(encoding="utf-8"))

    def test_only_two_pre_specified_alternatives(self):
        self.assertEqual(
            self.evaluation["alternatives_pre_specified_before_run"],
            ["weather_context_hgb", "combined_pca_logistic"],
        )
        self.assertEqual(set(self.evaluation["models"]), {"weather_context_hgb", "combined_pca_logistic"})
        self.assertFalse(self.evaluation["acceptance_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])

    def test_stress_cohort_is_disjoint_and_not_used_for_selection(self):
        stress = self.evaluation["scene_first_stress"]
        self.assertEqual(stress["positives"], 3)
        self.assertEqual(stress["negatives"], 1120)
        self.assertTrue(all(value == 0 for value in stress["overlap_with_event_first_development"].values()))
        self.assertFalse(stress["selection_use"])
        self.assertFalse(stress["threshold_tuning_use"])

    def test_same_frozen_threshold_and_no_joint_90(self):
        for collection in (self.evaluation["baseline_reference"], self.evaluation["models"]):
            for metrics in collection.values():
                grouped = metrics["incident_grouped_oof"]
                stress = metrics["scene_first_2023_stress"]
                self.assertAlmostEqual(grouped["threshold"], stress["threshold"], places=15)
                self.assertFalse(grouped["joint_90_met_at_same_threshold"])
                self.assertFalse(stress["joint_90_met_at_same_threshold"])
                self.assertFalse(stress["threshold_changed_after_stress_labels"])
        predictions = pd.read_csv(OUTPUT / "predictions.csv", low_memory=False)
        self.assertTrue(((predictions.score >= predictions.threshold) == predictions.predicted).all())

    def test_leakage_and_missingness_audit(self):
        leakage = self.analysis["leakage_audit"]
        self.assertTrue(leakage["all_dependency_group_overlaps_zero"])
        self.assertTrue(leakage["all_scene_overlaps_zero"])
        self.assertFalse(leakage["all_stratified_folds_chronological"])
        self.assertEqual(leakage["original_image_age_missing_by_label"], {"0": 360, "1": 0})
        self.assertEqual(leakage["derived_image_age_missing"], 0)
        self.assertFalse(leakage["original_image_age_used"])
        self.assertTrue(all(metrics["maximum_feature_missingness"] == 0 for metrics in self.analysis["models"].values()))

    def test_precision_recall_curves_cover_exact_models(self):
        curves = pd.read_csv(OUTPUT / "precision_recall_curves.csv")
        self.assertEqual(
            set(curves.model),
            {"logistic", "summary_hgb", "weather_context_hgb", "combined_pca_logistic"},
        )
        self.assertTrue(curves.precision.between(0, 1).all())
        self.assertTrue(curves.recall.between(0, 1).all())

    def test_manifest_hashes_reproduce(self):
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["acceptance_evaluated"])
        self.assertNotIn("manifest.json", manifest["files"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()