import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class IsdThunderPilotTests(unittest.TestCase):
 def test_freeze(self):
  c=json.loads((ROOT/'config/isd_thunder_pilot_v1.json').read_text());self.assertEqual(len(c['stations']),22);self.assertTrue(c['forbidden']['call_thunder_lightning_event']);self.assertTrue(c['forbidden']['performance_claim']);self.assertTrue(c['forbidden']['acceptance_2024']);self.assertTrue(c['forbidden']['acceptance_2025'])
 def test_result_if_present(self):
  p=ROOT/'artifacts/isd_thunder_pilot_v1/summary.json'
  if not p.exists():self.skipTest('not run')
  s=json.loads(p.read_text());self.assertFalse(s['performance_claim_allowed']);self.assertFalse(s['acceptance_2024_accessed']);self.assertFalse(s['acceptance_2025_accessed']);self.assertFalse(s['south_africa_reused'])
if __name__=='__main__':unittest.main()