import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LocalModisViTests(unittest.TestCase):
    def test_source_freeze(self):
        config = json.loads((ROOT / "config/local_modis_vi_v1.json").read_text())
        self.assertEqual(config["source"]["short_name"], "MOD13A2")
        self.assertEqual(len(config["source"]["tiles"]), 8)
        self.assertTrue(set(config["source"]["years"]).isdisjoint(config["forbidden"]["years"]))
        self.assertLess(config["estimated_download_gb"], 20)
        self.assertIn("2016 day 353", config["source"]["allowed_boundary_composite"])


if __name__ == "__main__":
    unittest.main()