import hashlib
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ISEFReleaseTests(unittest.TestCase):
	def test_paper_reports_sealed_support_and_metrics(self):
		report = json.loads((ROOT / "artifacts/event_first_onset/evaluation.json").read_text(encoding="utf-8"))
		paper = (ROOT / "docs/ISEF_PAPER.md").read_text(encoding="utf-8")
		self.assertIn("| Test | 810 | 9 | 50 | 50 |", paper)
		self.assertIn("| Weather only | 0.0279 | 0.0185 | 0.6667 | 0.3970 |", paper)
		self.assertIn("| Combined | 0.0250 | 0.0202 | 1.0000 | 0.5456 |", paper)
		self.assertFalse(report["operationally_ready"])

	def test_frontend_has_accessibility_and_research_guards(self):
		html = (ROOT / "web/onset/index.html").read_text(encoding="utf-8")
		for required in ('aria-live="polite"', 'role="alert"',
						 'aria-label="Map of sampled hyperspectral study cells"',
						 "No operational alerts", "No cells match this lens"):
			self.assertIn(required, html)
		self.assertNotRegex(html, r"\sstyle=")
		self.assertNotIn("â", html)
		self.assertNotIn("Â", html)

	def test_release_manifest_hashes_and_blocks_operational_claims(self):
		manifest = json.loads((ROOT / "release/manifest.json").read_text(encoding="utf-8"))
		self.assertFalse(manifest["operationally_ready"])
		self.assertEqual(manifest["support"]["test"], {"rows": 810, "positives": 9, "scenes": 50, "groups": 50})
		for relative, metadata in manifest["files"].items():
			path = ROOT / relative
			self.assertTrue(path.is_file(), relative)
			self.assertEqual(path.stat().st_size, metadata["bytes"], relative)
			self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), metadata["sha256"], relative)


if __name__ == "__main__":
	unittest.main()
