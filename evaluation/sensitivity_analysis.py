"""Sensitivity analysis."""

import numpy as np
import pandas as pd
from typing import Dict


class SensitivityAnalysis:
    """Perform sensitivity analysis."""
    
    def __init__(self, model, base_features):
        """Initialize analysis."""
        self.model = model
        self.base_features = base_features
    
    def univariate_sensitivity(
        self,
        feature: str,
        perturbations: list = [-0.1, -0.05, 0, 0.05, 0.1]
    ) -> Dict:
        """Test sensitivity to single feature perturbation."""
        results = {}
        base_pred = self.model.predict_proba(self.base_features)[:, 1].mean()
        
        for pert in perturbations:
            perturbed = self.base_features.copy()
            perturbed[feature] *= (1 + pert)
            
            new_pred = self.model.predict_proba(perturbed)[:, 1].mean()
            results[pert] = {
                'prediction': new_pred,
                'change': new_pred - base_pred,
                'relative_change': (new_pred - base_pred) / base_pred if base_pred > 0 else 0
            }
        
        return results
