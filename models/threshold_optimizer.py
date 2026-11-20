"""Threshold optimization."""

import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score
from typing import Tuple


class ThresholdOptimizer:
    """Optimize classification threshold."""
    
    def __init__(self, metric: str = 'f1'):
        """
        Initialize threshold optimizer.
        
        Args:
            metric: Metric to optimize ('f1', 'precision', 'recall')
        """
        self.metric = metric
        self.best_threshold = 0.5
    
    def optimize(self, y_true: np.ndarray, y_proba: np.ndarray) -> float:
        """
        Find optimal threshold.
        
        Args:
            y_true: True labels
            y_proba: Predicted probabilities
            
        Returns:
            Optimal threshold
        """
        thresholds = np.linspace(0.01, 0.99, 100)
        scores = []
        
        for thresh in thresholds:
            y_pred = (y_proba >= thresh).astype(int)
            
            if self.metric == 'f1':
                score = f1_score(y_true, y_pred)
            elif self.metric == 'precision':
                score = precision_score(y_true, y_pred, zero_division=0)
            elif self.metric == 'recall':
                score = recall_score(y_true, y_pred, zero_division=0)
            
            scores.append(score)
        
        self.best_threshold = thresholds[np.argmax(scores)]
        return self.best_threshold
    
    def predict_with_threshold(self, y_proba: np.ndarray) -> np.ndarray:
        """Predict using optimal threshold."""
        return (y_proba >= self.best_threshold).astype(int)
