"""Logistic regression model."""

import numpy as np
from sklearn.linear_model import LogisticRegression


class LogisticModel:
    """Logistic regression wrapper."""
    
    def __init__(self, **kwargs):
        """Initialize logistic regression."""
        self.model = LogisticRegression(max_iter=1000, **kwargs)
    
    def fit(self, X, y):
        """Fit model."""
        self.model.fit(X, y)
        return self
    
    def predict(self, X):
        """Predict classes."""
        return self.model.predict(X)
    
    def predict_proba(self, X):
        """Predict probabilities."""
        return self.model.predict_proba(X)
    
    def get_feature_importance(self):
        """Get feature coefficients."""
        return self.model.coef_[0]
