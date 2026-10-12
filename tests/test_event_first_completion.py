import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.finish_event_first_study import verify_candidate_completion


class CompletionTests(unittest.TestCase):
    def test_partial_and_duplicate_extraction_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root / "spectral_candidates").mkdir()
            pd.DataFrame({"event_id":["first","second"]}).to_csv(root / "pre_forecast_scene_matches.csv",index=False)
            output=root / "spectral_candidates" / "fixture.csv"
            pd.DataFrame({"event_id":["first"]}).to_csv(output,index=False)
            with self.assertRaises(ValueError):
                verify_candidate_completion(root)
            pd.DataFrame({"event_id":["first","second","second"]}).to_csv(output,index=False)
            with self.assertRaises(ValueError):
                verify_candidate_completion(root)
            pd.DataFrame({"event_id":["first","second"]}).to_csv(output,index=False)
            verify_candidate_completion(root)


if __name__=="__main__":
    unittest.main()