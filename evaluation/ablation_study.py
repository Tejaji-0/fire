"""Ablation study evaluation."""

import pandas as pd
import numpy as np
from typing import Dict, List


class AblationStudy:
    """Run ablation studies to evaluate feature importance."""
    
    def __init__(self, model, metric_fn):
        """
        Initialize ablation study.
        
        Args:
            model: Model to evaluate
            metric_fn: Metric function
        """
        self.model = model
        self.metric_fn = metric_fn
    
    def run_feature_ablation(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        feature_groups: Dict[str, List[str]]
    ) -> pd.DataFrame:
        """
        Run feature group ablation.
        
        Args:
            X: Features
            y: Labels
            feature_groups: Dict of feature group names to feature lists
            
        Returns:
            Results DataFrame
        """
        results = []
        
        # Full model baseline
        baseline_score = self._evaluate(X, y)
        
        results.append({
            'ablation': 'full_model',
            'feature_count': X.shape[1],
            'score': baseline_score,
            'drop': 0
        })
        
        # Ablate each group
        for group_name, features in feature_groups.items():
            X_reduced = X.drop(columns=features, errors='ignore')
            
            if X_reduced.shape[1] > 0:
                score = self._evaluate(X_reduced, y)
                
                results.append({
                    'ablation': f'no_{group_name}',
                    'feature_count': X_reduced.shape[1],
                    'score': score,
                    'drop': baseline_score - score
                })
        
        return pd.DataFrame(results)
    
    def _evaluate(self, X, y):
        """Helper to evaluate model."""
        from sklearn.model_selection import cross_val_score
        scores = cross_val_score(self.model, X, y, cv=3, scoring=self.metric_fn)
        return scores.mean()
    
    def run_single_feature_ablation(
        self,
        X: pd.DataFrame,
        y: pd.Series
    ) -> pd.DataFrame:
        """Run ablation removing single features."""
        results = []
        baseline_score = self._evaluate(X, y)
        
        for feature in X.columns:
            X_reduced = X.drop(columns=[feature])
            score = self._evaluate(X_reduced, y)
            
            results.append({
                'feature': feature,
                'score_without': score,
                'importance': baseline_score - score
            })
        
        return pd.DataFrame(results).sort_values('importance', ascending=False)
