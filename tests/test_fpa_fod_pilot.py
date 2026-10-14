import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class FpaFodPilotTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=json.loads((ROOT/'config/fpa_fod_pilot_v1.json').read_text())
 def test_source_and_firewalls(self):
  self.assertEqual(self.c['source']['original_doi'],'10.2737/RDS-2013-0009.6');self.assertEqual(self.c['pilot_years'],[2018,2019,2020]);self.assertTrue(self.c['forbidden']['acceptance_2024']);self.assertTrue(self.c['forbidden']['acceptance_2025']);self.assertTrue(self.c['forbidden']['call_discovery_ignition']);self.assertTrue(self.c['forbidden']['relabel_for_performance'])
 def test_manifest_if_present(self):
  p=ROOT/self.c['raw_root']/'source_manifest.json'
  if not p.exists():self.skipTest('archive not prepared')
  m=json.loads(p.read_text());self.assertEqual(m['sqlite_integrity'],'ok');self.assertFalse(m['acceptance_2024_accessed']);self.assertFalse(m['acceptance_2025_accessed']);self.assertFalse(m['south_africa_reused'])
 def test_linkage_if_present(self):
  p=ROOT/self.c['artifact_root']/'summary.json'
  if not p.exists():self.skipTest('linkage not run')
  s=json.loads(p.read_text());self.assertFalse(s['target_changed']);self.assertEqual(s['rows_relabelled'],0);self.assertFalse(s['predictor_created']);self.assertFalse(s['acceptance_2024_accessed']);self.assertFalse(s['acceptance_2025_accessed'])
 def test_sensitivity_if_present(self):
  p=ROOT/self.c['artifact_root']/'label_sensitivity_summary.json'
  if not p.exists():self.skipTest('sensitivity not run')
  s=json.loads(p.read_text());self.assertEqual(s['wfigs_negative_fpa_exact_positive_rows'],669);self.assertEqual(s['wfigs_false_positives_explained_by_fpa_exact'],129);self.assertFalse(s['threshold_or_model_changed']);self.assertFalse(s['labels_rewritten']);self.assertFalse(s['target_changed']);self.assertFalse(s['acceptance_2024_accessed']);self.assertFalse(s['acceptance_2025_accessed'])
if __name__=='__main__':unittest.main()