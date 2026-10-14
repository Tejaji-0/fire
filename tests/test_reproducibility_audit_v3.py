import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/reproducibility_audit_v3"


class ReproducibilityAuditV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((OUTPUT / "audit.json").read_text(encoding="utf-8"))

    def test_all_saved_evidence_reproduces(self):
        self.assertEqual(self.audit["cases_audited"], 14)
        self.assertEqual(self.audit["metric_values_audited"], 154)
        self.assertEqual(self.audit["bootstrap_endpoints_audited"], 84)
        self.assertLessEqual(self.audit["maximum_metric_absolute_difference"], 2e-16)
        self.assertLessEqual(self.audit["maximum_bootstrap_endpoint_absolute_difference"], 2e-16)
        self.assertTrue(self.audit["bootstrap_invalid_replicate_counts_match"])
        self.assertTrue(self.audit["all_persisted_threshold_decisions_reproduce"])

    def test_no_training_acceptance_or_joint_90_claim(self):
        self.assertFalse(self.audit["models_trained"])
        self.assertFalse(self.audit["acceptance_evaluated"])
        self.assertFalse(self.audit["south_africa_reused"])
        self.assertFalse(self.audit["selection_audit"]["any_joint_90"])
        self.assertEqual(
            self.audit["selection_audit"]["strongest_precision_with_recall_at_least_0.90"],
            "weather_context_hgb",
        )
        self.assertEqual(self.audit["selection_audit"]["highest_stress_precision"], "combined_pca_logistic")

    def test_reproduction_tables_are_complete(self):
        metrics = pd.read_csv(OUTPUT / "metric_reproduction.csv")
        bootstrap = pd.read_csv(OUTPUT / "bootstrap_reproduction.csv")
        self.assertEqual(len(metrics), 154)
        self.assertEqual(metrics.case_id.nunique(), 14)
        self.assertEqual(len(bootstrap), 84)
        self.assertEqual(bootstrap.case_id.nunique(), 14)
        self.assertEqual(int((bootstrap.reported_invalid_replicates != bootstrap.reproduced_invalid_replicates).sum()), 0)

    def test_sparse_support_is_explicit(self):
        intervals = self.audit["sparse_support_intervals"]
        pca = intervals["v2:scene_first_2023_stress:combined_pca_logistic"]
        self.assertLess(pca["recall_clopper_pearson_95_independence_reference_only"][0], 0.30)
        self.assertEqual(pca["recall_clopper_pearson_95_independence_reference_only"][1], 1.0)
        self.assertIn("Only three positives", pca["warning"])

    def test_quota_stop_preserves_checkpoints(self):
        progress = json.loads((ROOT / "release/runtime_audit_dataset_v2/current_progress.json").read_text(encoding="utf-8"))
        self.assertTrue(progress["stopped"])
        self.assertTrue(progress["checkpoint_state_preserved"])
        self.assertEqual(progress["completed_rows"], 94008)
        self.assertEqual(progress["checkpoints"], 340)
        self.assertEqual(progress["active_processes"], [])

    def test_manifest_hashes_reproduce(self):
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["acceptance_evaluated"])
        self.assertFalse(manifest["models_trained"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()