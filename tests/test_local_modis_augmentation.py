import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class LocalModisAugmentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = json.loads((ROOT/'artifacts/local_modis_augmentation_v1/evaluation.json').read_text())
    def test_frozen_result(self):
        s=self.e['selection'];self.assertEqual(s['selected_candidate'],'weather_modis_hgb');self.assertFalse(s['interim_70_70']);self.assertFalse(s['primary_90_90'])
        r=s['candidate_reports']['weather_modis_hgb'];self.assertAlmostEqual(r['average_precision'],0.013915378948140288);self.assertAlmostEqual(r['best_precision_at_recall_90'],0.0054687982223319545)
    def test_firewalls(self):
        self.assertFalse(self.e['acceptance_2024_evaluated']);self.assertFalse(self.e['acceptance_2025_evaluated']);self.assertFalse(self.e['south_africa_reused']);self.assertFalse(self.e['outer_evaluation_performed']);self.assertFalse(self.e['operationally_ready'])

if __name__=='__main__':unittest.main()