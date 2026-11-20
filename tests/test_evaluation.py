"""Test suite for evaluation module."""

import pytest
import numpy as np
from evaluation import calculate_metrics


def test_calculate_metrics():
    """Test metrics calculation."""
    y_true = np.array([0, 1, 1, 0, 1])
    y_pred = np.array([0.1, 0.9, 0.8, 0.2, 0.7])
    
    metrics = calculate_metrics(y_true, y_pred)
    
    assert 'auc' in metrics
    assert 0 <= metrics['auc'] <= 1
