import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class FpaCauseAugmentationTests(unittest.TestCase):
 def test_result_if_present(self):
  p=ROOT/'artifacts/fpa_cause_augmentation_v1/evaluation.json'
  if not p.exists():self.skipTest('not run')
  e=json.loads(p.read_text());s=e['selection'];self.assertEqual(s['selected_candidate'],'weather_modis_roads_cause_hgb');self.assertFalse(s['interim_70_70']);self.assertFalse(s['primary_90_90']);self.assertAlmostEqual(s['candidate_reports']['weather_modis_roads_cause_hgb']['average_precision'],0.01868181659808221);self.assertFalse(e['event_level_lightning_used']);self.assertFalse(e['acceptance_2024_evaluated']);self.assertFalse(e['acceptance_2025_evaluated']);self.assertFalse(e['south_africa_reused']);self.assertFalse(e['outer_evaluation_performed']);self.assertFalse(e['operationally_ready'])
if __name__=='__main__':unittest.main()