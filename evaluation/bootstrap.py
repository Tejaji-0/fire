import numpy as np
from sklearn.metrics import roc_auc_score
from typing import Callable, Dict, Tuple
class BootstrapEvaluator:
    def __init__(self, n_bootstrap: int = 1000, random_state: int = 42):
        self.n_bootstrap = n_bootstrap
        self.random_state = random_state
        np.random.seed(random_state)
    def evaluate(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        metric_fn: Callable = roc_auc_score
    ) -> Dict:
        n_samples = len(y_true)
        scores = []
        for _ in range(self.n_bootstrap):
            indices = np.random.choice(n_samples, n_samples, replace=True)
            y_true_boot = y_true[indices]
            y_pred_boot = y_pred[indices]
            if len(np.unique(y_true_boot)) > 1:
                score = metric_fn(y_true_boot, y_pred_boot)
                scores.append(score)
        scores = np.array(scores)
        return {
            'mean': float(np.mean(scores)),
            'std': float(np.std(scores)),
            'ci_95_lower': float(np.percentile(scores, 2.5)),
            'ci_95_upper': float(np.percentile(scores, 97.5)),
            'ci_90_lower': float(np.percentile(scores, 5)),
            'ci_90_upper': float(np.percentile(scores, 95))
        }
    def compare_models(
        self,
        y_true: np.ndarray,
        y_pred_1: np.ndarray,
        y_pred_2: np.ndarray,
        metric_fn: Callable = roc_auc_score
    ) -> Dict:
        n_samples = len(y_true)
        differences = []
        for _ in range(self.n_bootstrap):
            indices = np.random.choice(n_samples, n_samples, replace=True)
            y_true_boot = y_true[indices]
            y_pred_1_boot = y_pred_1[indices]
            y_pred_2_boot = y_pred_2[indices]
            if len(np.unique(y_true_boot)) > 1:
                score_1 = metric_fn(y_true_boot, y_pred_1_boot)
                score_2 = metric_fn(y_true_boot, y_pred_2_boot)
                differences.append(score_1 - score_2)
        differences = np.array(differences)
        return {
            'mean_difference': float(np.mean(differences)),
            'p_value': float(np.mean(differences <= 0)),
            'ci_95': (float(np.percentile(differences, 2.5)),
                     float(np.percentile(differences, 97.5)))
        }