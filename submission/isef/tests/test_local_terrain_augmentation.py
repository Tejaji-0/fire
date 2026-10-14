import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/local_terrain_augmentation_v1"
TERRAIN = ROOT / "data/processed/local_terrain_v1"


class LocalTerrainAugmentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))

    def test_terrain_complete_and_local(self):
        path = TERRAIN / "terrain_manifest.json"
        if not path.exists() and (ROOT / "submission_metadata.json").exists():
            path = ROOT / "environment/local_terrain_manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["rows"], 123962)
        self.assertFalse(manifest["earth_engine_used"])
        self.assertFalse(manifest["acceptance_accessed"])

    def test_terrain_gain_and_gates(self):
        selection = self.evaluation["selection"]
        self.assertEqual(selection["selected_candidate"], "weather_terrain_hgb")
        self.assertAlmostEqual(selection["relative_ap_improvement"], 0.0028433264718545903, places=15)
        self.assertFalse(selection["material_improvement"])
        self.assertFalse(selection["joint_70"])
        self.assertFalse(selection["joint_90"])
        self.assertLess(selection["candidate_reports"]["weather_terrain_hgb"]["best_precision_at_recall_70"], 0.01)

    def test_no_outer_or_acceptance_use(self):
        self.assertFalse(self.evaluation["outer_evaluation_performed"])
        self.assertFalse(self.evaluation["acceptance_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])
        self.assertFalse(self.evaluation["earth_engine_used"])

    def test_selected_predictions_and_manifest(self):
        if (ROOT / "submission_metadata.json").exists():
            self.assertTrue((ARTIFACTS / "selected_model_for_future_acceptance.joblib").exists())
            return
        rows = pd.read_csv(ARTIFACTS / "selected_rolling_oof_predictions.csv.gz", low_memory=False)
        report = self.evaluation["selection"]["candidate_reports"]["weather_terrain_hgb"]
        self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())
        self.assertAlmostEqual(rows.loc[rows.predicted & rows.label.eq(1)].shape[0] / rows.predicted.sum(), report["best_precision_at_recall_90"], places=15)
        manifest = json.loads((ARTIFACTS / "manifest.json").read_text(encoding="utf-8"))
        for name, digest in manifest["files"].items():
            self.assertEqual(hashlib.sha256((ARTIFACTS / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()