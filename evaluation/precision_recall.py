"""Precision-recall utilities."""

from sklearn.metrics import precision_recall_curve, average_precision_score
import numpy as np


def calculate_pr_metrics(y_true, y_scores):
    """Calculate PR curve metrics."""
    precision, recall, thresholds = precision_recall_curve(y_true, y_scores)
    ap_score = average_precision_score(y_true, y_scores)
    
    return {
        'precision': precision,
        'recall': recall,
        'thresholds': thresholds,
        'average_precision': ap_score
    }
