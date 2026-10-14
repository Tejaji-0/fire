import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd

from scripts.run_existing_data_reuse_evaluation import (
    OUTPUT,
    development_cohort,
    temporal_partition,
)


class ExistingDataReuseTests(unittest.TestCase):
    def test_image_age_is_uniformly_derived(self):
        frame, prepared, _, _ = development_cohort()
        self.assertTrue(frame.loc[frame.label.eq(0), "image_age_days"].isna().all())
        self.assertFalse(prepared["image_age_days"].isna().any())
        expected = (
            pd.to_datetime(frame.prediction_date, utc=True)
            - pd.to_datetime(frame.acquisition_time, utc=True)
        ).dt.total_seconds() / 86400
        self.assertTrue(expected.equals(prepared["image_age_days"]))

    def test_temporal_partition_is_group_scene_and_time_disjoint(self):
        frame, _, _, _ = development_cohort()
        fit, check, metadata = temporal_partition(frame)
        self.assertGreater(metadata["crossing_groups_excluded"], 0)
        self.assertLess(pd.to_datetime(frame.iloc[fit].prediction_date).max(),
                        pd.to_datetime(frame.iloc[check].prediction_date).min())
        for column in ("split_group", "scene_id", "sample_id"):
            self.assertFalse(set(frame.iloc[fit][column]) & set(frame.iloc[check][column]))

    def test_saved_evaluation_is_development_only_and_threshold_consistent(self):
        report = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "complete_existing_development_reuse")
        self.assertIn("Dataset V2 sealed acceptance", report["excluded_evidence"])
        predictions = pd.read_csv(OUTPUT / "predictions.csv")
        for evaluation, models in report["evaluations"].items():
            if evaluation == "leave_region_out":
                metric_sets = [metrics for region in models.values() for metrics in region.values()]
            else:
                metric_sets = list(models.values())
            for metrics in metric_sets:
                self.assertFalse(metrics["joint_90_met_at_same_threshold"])
        for (evaluation, model), rows in predictions.groupby(["evaluation", "model"]):
            if evaluation.startswith("leave_region_out_"):
                region = evaluation.removeprefix("leave_region_out_").replace("_", " ").title()
                threshold = report["evaluations"]["leave_region_out"][region][model]["threshold"]
            else:
                threshold = report["evaluations"][evaluation][model]["threshold"]
            self.assertEqual(rows.threshold.nunique(), 1)
            self.assertAlmostEqual(rows.threshold.iloc[0], threshold, places=15)
            self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())

    def test_manifest_hashes_reproduce(self):
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["acceptance_evaluated"])
        self.assertNotIn("manifest.json", manifest["files"])
        for name, expected in manifest["files"].items():
            actual = hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest()
            self.assertEqual(actual, expected)

    def test_release_manifest_includes_experiment_manifest(self):
        release = json.loads((OUTPUT.parents[1] / "release/manifest.json").read_text(encoding="utf-8"))
        self.assertIn("artifacts/existing_data_reuse_v1/manifest.json", release["files"])
        self.assertFalse(release["operationally_ready"])


if __name__ == "__main__":
    unittest.main()