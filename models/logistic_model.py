import numpy as np
from sklearn.linear_model import LogisticRegression
class LogisticModel:
    def __init__(self, **kwargs):
        self.model = LogisticRegression(max_iter=1000, **kwargs)
    def fit(self, X, y):
        self.model.fit(X, y)
        return self
    def predict(self, X):
        return self.model.predict(X)
    def predict_proba(self, X):
        return self.model.predict_proba(X)
    def get_feature_importance(self):
        return self.model.coef_[0]