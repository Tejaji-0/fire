import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class HumanTimingTests(unittest.TestCase):
 def test_config(self):
  c=json.loads((ROOT/'config/human_timing_augmentation_v1.json').read_text());self.assertTrue(c['forbidden']['post_issue_features']);self.assertTrue(c['forbidden']['acceptance_2024']);self.assertTrue(c['forbidden']['acceptance_2025'])
 def test_result_if_present(self):
  p=ROOT/'artifacts/human_timing_augmentation_v1/evaluation.json'
  if not p.exists():self.skipTest('not run')
  e=json.loads(p.read_text());s=e['selection'];self.assertEqual(s['selected_candidate'],'full_baseline_hgb');self.assertFalse(s['interim_70_70']);self.assertFalse(s['primary_90_90']);self.assertAlmostEqual(s['candidate_reports']['full_baseline_hgb']['average_precision'],0.01868181659808221);self.assertFalse(e['acceptance_2024_evaluated']);self.assertFalse(e['acceptance_2025_evaluated']);self.assertFalse(e['south_africa_reused']);self.assertFalse(e['outer_evaluation_performed']);self.assertFalse(e['operationally_ready'])
if __name__=='__main__':unittest.main()