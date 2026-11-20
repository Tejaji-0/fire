"""Evaluation metrics."""
from sklearn.metrics import roc_auc_score, average_precision_score

def calculate_metrics(y_true, y_pred):
    return {
        'auc': roc_auc_score(y_true, y_pred),
        'ap': average_precision_score(y_true, y_pred)
    }
