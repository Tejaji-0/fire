import json
import unittest

import pandas as pd

from train_event_first_onset import has_minimum_test_support


class SerializationTests(unittest.TestCase):
    def test_support_flag_is_native_boolean_and_strict_json(self) -> None:
        for labels,expected in [([0]*99,False),([1]*2+[0]*100,False),([1]*20+[0]*80,True),([1]*100,False)]:
            with self.subTest(positives=sum(labels),rows=len(labels)):
                result=has_minimum_test_support(pd.DataFrame({"label":labels}))
                self.assertIs(type(result),bool)
                self.assertIs(result,expected)
                self.assertIs(json.loads(json.dumps({"test_has_minimum_support":result},allow_nan=False))["test_has_minimum_support"],expected)


if __name__=="__main__":
    unittest.main()