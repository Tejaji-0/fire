import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class FpaCauseClimatologyTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=json.loads((ROOT/'config/fpa_cause_climatology_v1.json').read_text())
 def test_freeze(self):self.assertEqual(self.c['history_years'],[1992,2017]);self.assertTrue(self.c['forbidden']['fires_after_2017']);self.assertTrue(self.c['forbidden']['call_natural_verified_lightning']);self.assertTrue(self.c['forbidden']['acceptance_2024']);self.assertTrue(self.c['forbidden']['acceptance_2025'])
 def test_features_if_present(self):
  p=ROOT/self.c['processed_root']/'feature_manifest.json'
  if not p.exists():self.skipTest('not built')
  m=json.loads(p.read_text());self.assertEqual(m['rows'],123962*6);self.assertFalse(m['post_2017_fires_used']);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed'])
if __name__=='__main__':unittest.main()