import json
import hashlib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LocalGridmetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(
            (ROOT / "config/local_gridmet_v1.json").read_text(encoding="utf-8")
        )

    def test_development_years_exclude_sealed_years(self):
        years = set(self.config["source"]["years"])
        self.assertTrue(years.isdisjoint(self.config["forbidden"]["years"]))
        self.assertEqual(min(years), 2017)
        self.assertEqual(max(years), 2023)

    def test_required_published_indices_are_frozen(self):
        self.assertEqual(
            set(self.config["source"]["variables"]),
            {"erc", "bi", "fm100", "fm1000"},
        )
        self.assertEqual(self.config["source"]["license"], "CC0")

    def test_download_manifest_when_present(self):
        root = ROOT / self.config["raw_root"]
        path = root / "source_manifest.json"
        if not path.exists():
            self.skipTest("gridMET has not been downloaded")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["files"]), 28)
        self.assertFalse(manifest["acceptance_2024_accessed"])
        self.assertFalse(manifest["acceptance_2025_accessed"])
        for name, metadata in manifest["files"].items():
            source = root / name
            self.assertEqual(source.stat().st_size, metadata["bytes"])
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(digest, metadata["sha256"])


if __name__ == "__main__":
    unittest.main()