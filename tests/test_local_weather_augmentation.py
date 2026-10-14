import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/local_weather_power_augmentation_v1"
WEATHER = ROOT / "data/processed/local_weather_power_v1"


class LocalWeatherAugmentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))

    def test_weather_source_complete_and_local(self):
        manifest_path = WEATHER / "weather_manifest.json"
        if not manifest_path.exists() and (ROOT / "submission_metadata.json").exists():
            manifest_path = ROOT / "environment/local_weather_power_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["blocks"], 355)
        self.assertEqual(manifest["rows"], 907380)
        self.assertFalse(manifest["earth_engine_used"])
        self.assertFalse(manifest["acceptance_accessed"])

    def test_weather_material_improvement_and_gates(self):
        selection = self.evaluation["selection"]
        self.assertEqual(selection["selected_candidate"], "history_weather_hgb")
        self.assertAlmostEqual(selection["success"]["relative_ap_improvement"], 0.21097609029304532, places=15)
        self.assertFalse(selection["success"]["material_ap_improvement"])
        self.assertFalse(selection["success"]["joint_70"])
        self.assertFalse(selection["success"]["joint_90"])

    def test_selected_predictions_reproduce(self):
        rows = pd.read_csv(ARTIFACTS / "selected_rolling_oof_predictions.csv.gz", low_memory=False)
        audit = json.loads((ARTIFACTS / "reproduction_audit.json").read_text(encoding="utf-8"))
        self.assertTrue(((rows.score >= rows.threshold) == rows.predicted).all())
        tn, fp, fn, tp = confusion_matrix(rows.label, rows.predicted, labels=[0, 1]).ravel()
        self.assertEqual([int(tn), int(fp), int(fn), int(tp)], [audit["tn"], audit["fp"], audit["fn"], audit["tp"]])
        self.assertAlmostEqual(precision_score(rows.label, rows.predicted), audit["precision"], places=15)
        self.assertAlmostEqual(recall_score(rows.label, rows.predicted), audit["recall"], places=15)

    def test_no_outer_or_held_out_evaluation(self):
        self.assertFalse(self.evaluation["outer_evaluation_performed"])
        self.assertFalse(self.evaluation["acceptance_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])
        self.assertFalse(self.evaluation["earth_engine_used"])

    def test_manifest_hashes(self):
        if (ROOT / "submission_metadata.json").exists():
            self.assertTrue((ARTIFACTS / "selected_model_for_future_acceptance.joblib").exists())
            return
        manifest = json.loads((ARTIFACTS / "manifest.json").read_text(encoding="utf-8"))
        for name, digest in manifest["files"].items():
            self.assertEqual(hashlib.sha256((ARTIFACTS / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()