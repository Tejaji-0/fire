import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class MultimodalWildfireProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(
            (ROOT / "config/multimodal_wildfire_v1.json").read_text(encoding="utf-8")
        )

    def test_acceptance_years_are_prohibited_during_development(self):
        years = self.config["years"]
        development = set(years["train"] + years["temporal_checks"])
        self.assertTrue(development.isdisjoint(years["sealed_prohibited"]))
        self.assertEqual(years["future_acceptance"], 2025)
        self.assertFalse(self.config["acceptance_evaluated"])

    def test_success_gate_is_one_frozen_natural_prevalence_threshold(self):
        gate = self.config["success_gate"]
        self.assertEqual(gate["precision"], 0.90)
        self.assertEqual(gate["recall"], 0.90)
        self.assertEqual(gate["interim_precision"], 0.70)
        self.assertEqual(gate["interim_recall"], 0.70)
        self.assertTrue(gate["same_frozen_threshold"])
        self.assertTrue(gate["natural_prevalence"])
        self.assertTrue(
            self.config["selection"]["one_model_one_horizon_one_threshold_frozen"]
        )

    def test_forbidden_leakage_and_reuse(self):
        forbidden = self.config["forbidden"]
        self.assertTrue(forbidden["acceptance_2024_access"])
        self.assertTrue(forbidden["acceptance_2025_access_before_freeze"])
        self.assertTrue(forbidden["south_africa_tuning_or_reuse"])
        self.assertTrue(forbidden["post_issue_predictors"])
        self.assertTrue(forbidden["test_threshold_tuning"])

    def test_external_targets_are_separate(self):
        external = self.config["external_transfer"]
        self.assertTrue(external["reported_separately_from_primary_target"])
        self.assertFalse(external["south_africa_reused"])


if __name__ == "__main__":
    unittest.main()