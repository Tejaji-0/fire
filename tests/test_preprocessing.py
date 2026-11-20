import pytest
import pandas as pd
import numpy as np
from preprocessing import IncidentCleaner, DataQuality
class TestIncidentCleaner:
    def test_clean_size(self):
        df = pd.DataFrame({
            'acres': [0.5, 100, 1000, np.nan]
        })
        cleaner = IncidentCleaner(min_acres=1.0)
        cleaned = cleaner.clean_size(df)
        assert len(cleaned) == 2
class TestDataQuality:
    def test_completeness_report(self):
        df = pd.DataFrame({
            'col1': [1, 2, np.nan],
            'col2': ['a', 'b', 'c']
        })
        dq = DataQuality(df)
        report = dq.completeness_report()
        assert 'col1' in report
        assert report['col1']['missing'] == 1