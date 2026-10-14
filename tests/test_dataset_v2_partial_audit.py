import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/dataset_v2_partial_audit_v1"


class DatasetV2PartialAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((OUTPUT / "audit.json").read_text(encoding="utf-8"))

    def test_all_checkpoint_integrity_checks_pass(self):
        integrity = self.audit["integrity"]
        self.assertEqual(integrity["checkpoint_files"], 340)
        self.assertEqual(integrity["feature_batch_files"], 340)
        self.assertEqual(integrity["checkpoint_rows"], 94008)
        self.assertEqual(integrity["unique_sample_ids"], 94008)
        self.assertEqual(integrity["schema_count"], 1)
        self.assertTrue(integrity["checkpoint_and_data_stems_match"])
        self.assertTrue(integrity["all_signatures_match"])
        self.assertTrue(integrity["all_data_hashes_match"])
        self.assertTrue(integrity["all_rows_match_frozen_batches"])

    def test_partial_coverage_is_sequential_and_not_trainable(self):
        coverage = self.audit["coverage"]
        self.assertEqual(coverage["only_years_present"], [2018])
        self.assertEqual(coverage["first_extracted_issue_date"], "2018-05-01")
        self.assertEqual(coverage["last_extracted_issue_date"], "2018-10-20")
        self.assertEqual(coverage["complete_dates"], 173)
        self.assertEqual(coverage["partial_dates"], 0)
        self.assertEqual(coverage["absent_dates"], 931)
        self.assertEqual(self.audit["resume"]["next_batch"], "2018_20181021_000000")
        self.assertFalse(self.audit["bias_assessment"]["safe_for_training_or_model_selection"])
        self.assertFalse(self.audit["bias_assessment"]["partial_rows_used_for_labels"])
        self.assertFalse(self.audit["bias_assessment"]["partial_rows_used_for_training"])

    def test_observation_and_missingness_are_descriptive_only(self):
        quality = self.audit["quality"]
        self.assertEqual(quality["observation_opportunity_valid_rows"], 94008)
        self.assertEqual(quality["observation_opportunity_invalid_rows"], 0)
        self.assertEqual(quality["observation_opportunity_null_rows"], 0)
        self.assertEqual(quality["rows_with_any_dynamic_missing"], 996)
        self.assertEqual(quality["rows_with_all_era5_missing"], 864)
        self.assertEqual(quality["rows_with_all_smap_missing"], 386)
        self.assertEqual(quality["rows_with_all_era5_and_smap_missing"], 254)
        self.assertEqual(quality["total_infinite_values"], 0)

    def test_coverage_tables_match_report(self):
        coverage = pd.read_csv(OUTPUT / "coverage_by_date.csv")
        self.assertEqual(len(coverage), 1104)
        self.assertEqual(int(coverage.extracted_rows.sum()), 94008)
        first_absent = coverage.loc[coverage.status.eq("absent")].iloc[0]
        self.assertEqual(str(first_absent.issue_date), "2018-10-21")
        states = pd.read_csv(OUTPUT / "coverage_by_state.csv")
        self.assertEqual(len(states), 11)
        self.assertLessEqual(states.share_difference.abs().max(), 0.000411)

    def test_firewalls_and_manifest(self):
        self.assertFalse(self.audit["acceptance_evaluated"])
        self.assertFalse(self.audit["acceptance_records_opened"])
        self.assertFalse(self.audit["models_trained"])
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["acceptance_evaluated"])
        self.assertFalse(manifest["models_trained"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()