"""Threshold analysis."""

import numpy as np
from sklearn.metrics import (
    precision_recall_curve,
    roc_curve,
    f1_score,
    precision_score,
    recall_score
)
import matplotlib.pyplot as plt


class ThresholdAnalysis:
    """Analyze classification thresholds."""
    
    def __init__(self):
        """Initialize analyzer."""
        pass
    
    def pr_curve(self, y_true: np.ndarray, y_prob: np.ndarray):
        """Compute and plot precision-recall curve."""
        precision, recall, thresholds = precision_recall_curve(y_true, y_prob)
        
        plt.figure(figsize=(8, 6))
        plt.plot(recall, precision, 'b-')
        plt.xlabel('Recall')
        plt.ylabel('Precision')
        plt.title('Precision-Recall Curve')
        plt.grid(True)
        
        return plt, precision, recall, thresholds
    
    def roc_analysis(self, y_true: np.ndarray, y_prob: np.ndarray):
        """Compute ROC curve."""
        fpr, tpr, thresholds = roc_curve(y_true, y_prob)
        
        from sklearn.metrics import auc
        auc_score = auc(fpr, tpr)
        
        plt.figure(figsize=(8, 6))
        plt.plot(fpr, tpr, 'b-', label=f'ROC curve (AUC = {auc_score:.3f})')
        plt.plot([0, 1], [0, 1], 'k--')
        plt.xlabel('False Positive Rate')
        plt.ylabel('True Positive Rate')
        plt.title('ROC Curve')
        plt.legend()
        plt.grid(True)
        
        return plt, fpr, tpr, thresholds, auc_score
    
    def find_optimal_thresholds(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        metrics: List[str] = ['f1', 'precision', 'recall']
    ) -> dict:
        """Find optimal thresholds for different metrics."""
        thresholds = np.linspace(0.01, 0.99, 100)
        results = {}
        
        for metric in metrics:
            scores = []
            
            for thresh in thresholds:
                y_pred = (y_prob >= thresh).astype(int)
                
                if metric == 'f1':
                    score = f1_score(y_true, y_pred, zero_division=0)
                elif metric == 'precision':
                    score = precision_score(y_true, y_pred, zero_division=0)
                elif metric == 'recall':
                    score = recall_score(y_true, y_pred, zero_division=0)
                
                scores.append(score)
            
            best_idx = np.argmax(scores)
            results[metric] = {
                'threshold': thresholds[best_idx],
                'score': scores[best_idx]
            }
        
        return results
