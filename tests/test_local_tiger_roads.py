import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class TigerRoadTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=json.loads((ROOT/'config/local_tiger_roads_v1.json').read_text())
 def test_frozen_vintage(self):self.assertIn('2018-01-01',self.c['source']['vintage']);self.assertEqual(len(self.c['source']['state_fips']),11);self.assertTrue(self.c['forbidden']['current_road_snapshot'])
 def test_manifest_if_present(self):
  p=ROOT/self.c['raw_root']/'source_manifest.json'
  if not p.exists():self.skipTest('roads not downloaded')
  m=json.loads(p.read_text());self.assertEqual(len(m['files']),11);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed']);self.assertFalse(m['current_road_snapshot_used'])
 def test_features_if_present(self):
  p=ROOT/self.c['processed_root']/'feature_manifest.json'
  if not p.exists():self.skipTest('features not built')
  m=json.loads(p.read_text());self.assertEqual(m['rows'],123962);self.assertEqual(len(m['features']),6);self.assertFalse(m['current_road_snapshot_used']);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed'])
if __name__=='__main__':unittest.main()