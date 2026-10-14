import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class IsdThunderTests(unittest.TestCase):
 def test_config(self):
  c=json.loads((ROOT/'config/isd_thunder_v1.json').read_text());self.assertEqual(c['source']['years'],[2018,2019,2020,2021,2022,2023]);self.assertTrue(c['forbidden']['post_issue_observations']);self.assertTrue(c['forbidden']['call_thunder_lightning_event']);self.assertTrue(c['forbidden']['acceptance_2024']);self.assertTrue(c['forbidden']['acceptance_2025'])
 def test_station_manifest_if_present(self):
  p=ROOT/'data/raw/isd_thunder_v1/station_manifest.json'
  if not p.exists():self.skipTest('stations not frozen')
  m=json.loads(p.read_text());self.assertEqual(m['stations'],572);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed'])
 def test_source_manifest_if_present(self):
  p=ROOT/'data/processed/isd_thunder_v1/source_manifest.json'
  if not p.exists():self.skipTest('history not downloaded')
  m=json.loads(p.read_text());self.assertEqual(m['station_years_requested'],572*6);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed']);self.assertFalse(m['south_africa_reused'])
 def test_features_if_present(self):
  p=ROOT/'data/processed/isd_thunder_v1/feature_manifest.json'
  if not p.exists():self.skipTest('features not built')
  m=json.loads(p.read_text());self.assertTrue(m['strictly_pre_issue']);self.assertTrue(m['no_report_not_treated_as_verified_no_lightning']);self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed'])
if __name__=='__main__':unittest.main()