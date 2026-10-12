import unittest

import pandas as pd

from scripts.run_final_optimization_v2 import prepare_features


class LeakageCorrectionTests(unittest.TestCase):
    def test_image_age_is_derived_for_cases_and_controls(self):
        frame = pd.DataFrame({
            "prediction_date": ["2023-02-10", "2023-02-10"],
            "acquisition_time": ["2023-02-01T00:00:00+00:00", "2023-02-01T00:00:00+00:00"],
            "image_age_days": [9.0, None],
            "reflectance_1": [0.2, 0.3],
        })
        result = prepare_features(frame, ["reflectance_1"])
        self.assertEqual(result.image_age_days.tolist(), [9.0, 9.0])
        self.assertFalse(result.image_age_days.isna().any())

    def test_post_issue_or_unparseable_acquisition_fails_closed(self):
        for acquisition in ("2023-02-11T00:00:00+00:00", "invalid"):
            frame = pd.DataFrame({"prediction_date": ["2023-02-10"],
                                  "acquisition_time": [acquisition],
                                  "image_age_days": [None], "reflectance_1": [0.2]})
            with self.assertRaises(ValueError):
                prepare_features(frame, ["reflectance_1"])


if __name__ == "__main__":
    unittest.main()