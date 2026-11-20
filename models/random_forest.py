"""Random forest model."""

import numpy as np
from sklearn.ensemble import RandomForestClassifier


class RandomForestModel:
    """Random forest wrapper."""
    
    def __init__(
        self,
        n_estimators: int = 100,
        max_depth: int = 10,
        **kwargs
    ):
        """Initialize random forest."""
        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=42,
            **kwargs
        )
    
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
        """Get feature importances."""
        return self.model.feature_importances_
