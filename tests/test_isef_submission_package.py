import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT if (ROOT / "manifest.json").exists() else ROOT / "submission/isef"


class ISEFSubmissionPackageTests(unittest.TestCase):
    def test_manifest_hashes_and_minimal_size(self):
        manifest = json.loads((PACKAGE / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["operationally_ready"])
        self.assertFalse(manifest["acceptance_evaluated"])
        total = 0
        actual = {
            path.relative_to(PACKAGE).as_posix() for path in PACKAGE.rglob("*")
            if path.is_file() and path.name != "manifest.json"
        }
        self.assertEqual(actual, set(manifest["files"]))
        for relative, metadata in manifest["files"].items():
            path = PACKAGE / relative
            total += path.stat().st_size
            self.assertEqual(path.stat().st_size, metadata["bytes"], relative)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), metadata["sha256"], relative)
        self.assertLess(total, 55 * 1024 * 1024)

    def test_forbidden_data_is_absent(self):
        paths = [path.relative_to(PACKAGE).as_posix().lower() for path in PACKAGE.rglob("*")]
        forbidden = ("acceptance_sealed", "independent_holdout_v1", "data/raw", "feature_batches", ".env")
        self.assertFalse([path for path in paths if any(token in path for token in forbidden)])

    def test_manual_forms_are_not_fabricated(self):
        metadata = json.loads((PACKAGE / "submission_metadata.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(metadata["manual_submission_blockers"]), 3)
        forms = (PACKAGE / "forms/FORMS_CHECKLIST.md").read_text(encoding="utf-8")
        self.assertIn("does not create, backdate, sign, or claim approval", forms)

    def test_90_90_reports_are_packaged(self):
        final = (PACKAGE / "reports/90_90/FINAL_RESULTS.md").read_text(encoding="utf-8")
        self.assertIn("90/90 demonstrated: NO", final)
        self.assertIn("36.62%", final)
        self.assertIn("10.71%", final)
        ledger = pd.read_csv(PACKAGE / "reports/90_90/EXPERIMENT_LEDGER.csv")
        self.assertGreaterEqual(len(ledger), 13)
        self.assertIn("local_history_model_v1", set(ledger.experiment_id))
        self.assertIn("local_weather_power_augmentation_v1", set(ledger.experiment_id))
        self.assertIn("local_terrain_augmentation_v1", set(ledger.experiment_id))

    def test_standalone_verifier(self):
        result = subprocess.run(
            [sys.executable, "-B", "verify_submission.py"], cwd=PACKAGE,
            capture_output=True, text=True, check=True,
        )
        payload = json.loads(result.stdout)
        self.assertTrue(payload["verified"])
        self.assertFalse(payload["joint_90_90"])
        self.assertFalse(payload["operationally_ready"])


if __name__ == "__main__":
    unittest.main()