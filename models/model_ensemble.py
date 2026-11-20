"""Model ensemble methods."""

import numpy as np
from typing import List


class ModelEnsemble:
    """Ensemble multiple models."""
    
    def __init__(self, models: List, weights: List[float] = None):
        """
        Initialize ensemble.
        
        Args:
            models: List of fitted models
            weights: Optional weights for each model
        """
        self.models = models
        self.weights = weights if weights else [1.0 / len(models)] * len(models)
    
    def predict_proba(self, X) -> np.ndarray:
        """Weighted average of model predictions."""
        predictions = []
        
        for model in self.models:
            preds = model.predict_proba(X)[:, 1]
            predictions.append(preds)
        
        predictions = np.array(predictions)
        weights = np.array(self.weights).reshape(-1, 1)
        
        return (predictions * weights).sum(axis=0)
    
    def predict(self, X) -> np.ndarray:
        """Predict classes."""
        probs = self.predict_proba(X)
        return (probs > 0.5).astype(int)
