"""Calibration evaluation."""

import numpy as np
from sklearn.calibration import calibration_curve
import matplotlib.pyplot as plt


class CalibrationEvaluator:
    """Evaluate probability calibration."""
    
    def __init__(self, n_bins: int = 10):
        """Initialize evaluator."""
        self.n_bins = n_bins
    
    def evaluate(self, y_true: np.ndarray, y_prob: np.ndarray) -> dict:
        """
        Calculate calibration metrics.
        
        Args:
            y_true: True labels
            y_prob: Predicted probabilities
            
        Returns:
            Calibration metrics
        """
        prob_true, prob_pred = calibration_curve(
            y_true, y_prob, n_bins=self.n_bins
        )
        
        # Calculate calibration error
        calibration_error = np.mean(np.abs(prob_true - prob_pred))
        
        # Brier score
        brier_score = np.mean((y_prob - y_true) ** 2)
        
        return {
            'calibration_error': calibration_error,
            'brier_score': brier_score,
            'reliability_curve': (prob_true, prob_pred)
        }
    
    def plot_calibration(self, y_true: np.ndarray, y_prob: np.ndarray):
        """Plot calibration curve."""
        prob_true, prob_pred = calibration_curve(
            y_true, y_prob, n_bins=self.n_bins
        )
        
        plt.figure(figsize=(8, 6))
        plt.plot(prob_pred, prob_true, 's-', label='Model')
        plt.plot([0, 1], [0, 1], 'k--', label='Perfectly calibrated')
        plt.xlabel('Mean Predicted Probability')
        plt.ylabel('Fraction of Positives')
        plt.title('Calibration Curve')
        plt.legend()
        plt.grid(True)
        
        return plt
