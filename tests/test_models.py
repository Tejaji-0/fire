import pytest
import numpy as np
from models import BaselineModel, LogisticModel
class TestBaselineModel:
    def test_constant_prediction(self):
        model = BaselineModel('constant')
        X = np.random.randn(100, 10)
        y = np.random.randint(0, 2, 100)
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == 100