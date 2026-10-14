import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LocalGridmetAugmentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evaluation = json.loads(
            (ROOT / "artifacts/local_gridmet_augmentation_v1/evaluation.json").read_text()
        )

    def test_frozen_result(self):
        selection = self.evaluation["selection"]
        self.assertEqual(selection["selected_candidate"], "weather_gridmet_hgb")
        self.assertFalse(selection["interim_70_70"])
        self.assertFalse(selection["primary_90_90"])
        report = selection["candidate_reports"]["weather_gridmet_hgb"]
        self.assertAlmostEqual(report["best_precision_at_recall_90"], 0.005328874560939229)
        self.assertAlmostEqual(report["best_precision_at_recall_70"], 0.008610562623409732)

    def test_acceptance_firewall(self):
        self.assertFalse(self.evaluation["acceptance_2024_evaluated"])
        self.assertFalse(self.evaluation["acceptance_2025_evaluated"])
        self.assertFalse(self.evaluation["south_africa_reused"])
        self.assertFalse(self.evaluation["outer_evaluation_performed"])
        self.assertFalse(self.evaluation["operationally_ready"])


if __name__ == "__main__":
    unittest.main()