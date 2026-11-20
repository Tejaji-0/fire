import numpy as np
from sklearn.ensemble import RandomForestClassifier
class RandomForestModel:
    def __init__(
        self,
        n_estimators: int = 100,
        max_depth: int = 10,
        **kwargs
    ):
        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=42,
            **kwargs
        )
    def fit(self, X, y):
        self.model.fit(X, y)
        return self
    def predict(self, X):
        return self.model.predict(X)
    def predict_proba(self, X):
        return self.model.predict_proba(X)
    def get_feature_importance(self):
        return self.model.feature_importances_