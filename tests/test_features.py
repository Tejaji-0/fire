"""Test suite for features module."""

import pytest
import pandas as pd
import numpy as np
from features import WeatherFeatures


class TestWeatherFeatures:
    """Tests for weather features."""
    
    def test_lagged_features(self):
        """Test lagged feature creation."""
        df = pd.DataFrame({
            'date': pd.date_range('2023-01-01', periods=10),
            'temp': np.random.randn(10)
        })
        
        wf = WeatherFeatures()
        result = wf.lagged_features(df, ['temp'], lags=[1, 2])
        
        assert 'temp_lag1' in result.columns
