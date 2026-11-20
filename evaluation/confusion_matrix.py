"""Confusion matrix utilities."""

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns


class ConfusionMatrix:
    """Generate and visualize confusion matrices."""
    
    def __init__(self, y_true: np.ndarray, y_pred: np.ndarray):
        """Initialize with predictions."""
        self.cm = confusion_matrix(y_true, y_pred)
    
    def get_matrix(self) -> np.ndarray:
        """Get raw confusion matrix."""
        return self.cm
    
    def get_metrics(self) -> dict:
        """Calculate metrics from confusion matrix."""
        tn, fp, fn, tp = self.cm.ravel()
        
        return {
            'true_negatives': int(tn),
            'false_positives': int(fp),
            'false_negatives': int(fn),
            'true_positives': int(tp),
            'sensitivity': tp / (tp + fn) if (tp + fn) > 0 else 0,
            'specificity': tn / (tn + fp) if (tn + fp) > 0 else 0,
            'ppv': tp / (tp + fp) if (tp + fp) > 0 else 0,
            'npv': tn / (tn + fn) if (tn + fn) > 0 else 0
        }
    
    def plot(self, normalize: bool = False, figsize: tuple = (8, 6)):
        """Plot confusion matrix."""
        plt.figure(figsize=figsize)
        
        cm_display = self.cm.astype('float') / self.cm.sum(axis=1)[:, np.newaxis] if normalize else self.cm
        
        sns.heatmap(
            cm_display,
            annot=True,
            fmt='.2%' if normalize else 'd',
            cmap='Blues'
        )
        plt.ylabel('True Label')
        plt.xlabel('Predicted Label')
        plt.title('Confusion Matrix')
        
        return plt
