import hashlib,json,unittest
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/local_fuel_augmentation_v1';FUEL=ROOT/'data/processed/local_fuel_power_v1'
class LocalFuelTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.e=json.loads((ART/'evaluation.json').read_text())
 def test_source(self):
  p=FUEL/'weather_manifest.json'
  if not p.exists() and (ROOT/'submission_metadata.json').exists():p=ROOT/'environment/local_fuel_power_manifest.json'
  m=json.loads(p.read_text());self.assertEqual(m['rows'],907380);self.assertFalse(m['earth_engine_used']);self.assertFalse(m['acceptance_accessed'])
 def test_result(self):
  s=self.e['selection'];self.assertEqual(s['selected_candidate'],'weather_fuel_hgb');self.assertAlmostEqual(s['relative_ap_improvement'],0.015758875266442374,places=15);self.assertFalse(s['material_improvement']);self.assertFalse(s['joint_70']);self.assertFalse(s['joint_90'])
 def test_firewall(self):self.assertFalse(self.e['outer_evaluation_performed']);self.assertFalse(self.e['acceptance_evaluated']);self.assertFalse(self.e['south_africa_reused']);self.assertFalse(self.e['earth_engine_used'])
 def test_manifest(self):
  if (ROOT/'submission_metadata.json').exists():self.assertTrue((ART/'selected_model_for_future_acceptance.joblib').exists());return
  m=json.loads((ART/'manifest.json').read_text())
  for n,d in m['files'].items():self.assertEqual(hashlib.sha256((ART/n).read_bytes()).hexdigest(),d)
if __name__=='__main__':unittest.main()