import numpy as np
from typing import List
class ModelEnsemble:
    def __init__(self, models: List, weights: List[float] = None):
        self.models = models
        self.weights = weights if weights else [1.0 / len(models)] * len(models)
    def predict_proba(self, X) -> np.ndarray:
        predictions = []
        for model in self.models:
            preds = model.predict_proba(X)[:, 1]
            predictions.append(preds)
        predictions = np.array(predictions)
        weights = np.array(self.weights).reshape(-1, 1)
        return (predictions * weights).sum(axis=0)
    def predict(self, X) -> np.ndarray:
        probs = self.predict_proba(X)
        return (probs > 0.5).astype(int)