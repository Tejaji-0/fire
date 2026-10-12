"""Artifact contract fixtures only, not research observations."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import serve_onset_demo as demo


class ResearchReleaseTests(unittest.TestCase):
    def test_status_and_distinct_scores_require_verified_evaluation(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.object(demo,"ROOT",Path(directory)):
            root=Path(directory)/"artifacts/event_first_onset"
            root.mkdir(parents=True)
            cohort=root/"model_cohort.csv"
            cohort.write_text("fixture\n",encoding="utf-8")
            metrics={name:0.2 for name in ("average_precision","precision","recall","false_positive_rate","brier_score","threshold")}
            report={"cohort_sha256":hashlib.sha256(cohort.read_bytes()).hexdigest(),"support":{"test":{"rows":1,"positives":0}},"models":{name:{"test":metrics} for name in ("weather_only","hyperspectral_only","combined")},"limitations":["fixture limitation"]}
            pd.DataFrame([{"sample_id":"fixture","grid_x":10,"grid_y":10,"region":"India","prediction_date":"2024-01-01","label":0,"weather_only":0.1,"hyperspectral_only":0.2,"combined":0.3}]).to_csv(root/"test_predictions.csv",index=False)
            self.assertEqual(demo.cells()["features"],[])
            (root/"evaluation.json").write_text(json.dumps(report),encoding="utf-8")
            self.assertEqual(demo.cells()["features"][0]["properties"]["scores"],{"weather_only":0.1,"hyperspectral_only":0.2,"combined":0.3})
            self.assertFalse(demo.status()["operationally_ready"])
            self.assertEqual(demo.status()["test_support"]["rows"],1)
            cohort.write_text("changed\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"integrity"):
                demo.cells()


if __name__=="__main__":
    unittest.main()