"""Test suite for models module."""

import pytest
import numpy as np
from models import BaselineModel, LogisticModel


class TestBaselineModel:
    """Tests for baseline model."""
    
    def test_constant_prediction(self):
        """Test constant prediction."""
        model = BaselineModel('constant')
        X = np.random.randn(100, 10)
        y = np.random.randint(0, 2, 100)
        
        model.fit(X, y)
        preds = model.predict(X)
        
        assert len(preds) == 100
