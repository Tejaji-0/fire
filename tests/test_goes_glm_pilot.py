import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class GoesGlmPilotTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=json.loads((ROOT/'config/goes_glm_pilot_v1.json').read_text())
 def test_freeze(self):self.assertEqual(len(self.c['pilot_dates']),24);self.assertEqual(self.c['lookback_minutes'],15);self.assertTrue(self.c['forbidden']['acceptance_2024']);self.assertTrue(self.c['forbidden']['acceptance_2025']);self.assertTrue(self.c['forbidden']['deployment_precision_claim'])
 def test_result_if_present(self):
  p=ROOT/self.c['output_root']/'summary.json'
  if not p.exists():self.skipTest('pilot not run')
  s=json.loads(p.read_text());self.assertFalse(s['performance_claim_allowed']);self.assertFalse(s['acceptance_2024_accessed']);self.assertFalse(s['acceptance_2025_accessed']);self.assertFalse(s['south_africa_reused'])
if __name__=='__main__':unittest.main()