import json,unittest
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/local_opportunity_lineage_v2'
class CompleteOOFLineageTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.s=json.loads((OUT/'summary.json').read_text())
 def test_populations(self):self.assertEqual(self.s['full_fit_rows'],529943);self.assertEqual(self.s['full_fit_positives'],1419);self.assertEqual(self.s['pooled_oof_rows'],351055);self.assertEqual(self.s['pooled_oof_positives'],984)
 def test_fold_design(self):
  self.assertIn('2018-2019 are training-only',self.s['population_difference_reason']);self.assertTrue(all(x['incident_id_overlap_count']==0 for x in self.s['dependency_checks']))
 def test_prediction_multiplicity(self):
  d=pd.read_csv(OUT/'complete_row_lineage.csv.gz',usecols=['in_pooled_temporal_oof_evaluation','expected_oof_prediction_count','actual_oof_prediction_count','oof_exclusion_reason']);self.assertTrue((d.expected_oof_prediction_count==d.actual_oof_prediction_count).all());self.assertTrue((d.loc[~d.in_pooled_temporal_oof_evaluation,'oof_exclusion_reason']!='included').all())
 def test_firewalls(self):self.assertFalse(self.s['acceptance_2024_accessed']);self.assertFalse(self.s['acceptance_2025_accessed']);self.assertFalse(self.s['south_africa_reused'])
if __name__=='__main__':unittest.main()