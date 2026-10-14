import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class OpportunitySemanticsTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.s=json.loads((ROOT/'artifacts/local_opportunity_semantics_v1/audit_summary.json').read_text())
 def test_populations(self):self.assertEqual(self.s['full_cohort_rows'],529943);self.assertEqual(self.s['pooled_oof_rows'],351055);self.assertEqual(self.s['opportunity_id_duplicates'],0);self.assertEqual(self.s['cell_date_duplicates'],0)
 def test_selected_confusion(self):
  c=self.s['selected_oof_confusion'];self.assertEqual([c['tn'],c['fp'],c['fn'],c['tp']],[188947,161124,98,886]);self.assertEqual(self.s['rows_with_known_active_incident_at_issue'],1631)
 def test_metrics_exact(self):
  for row in self.s['metric_reproduction']:
   self.assertLess(row['ap_absolute_error'],1e-15);self.assertLess(row['p90_absolute_error'],1e-15);self.assertLess(row['p70_absolute_error'],1e-15);self.assertEqual(row['positive_class'],1);self.assertTrue(row['unit_row_weights'])
 def test_firewalls(self):self.assertFalse(self.s['acceptance_2024_accessed']);self.assertFalse(self.s['acceptance_2025_accessed']);self.assertFalse(self.s['south_africa_reused'])
if __name__=='__main__':unittest.main()