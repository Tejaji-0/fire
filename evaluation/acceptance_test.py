"""Acceptance test."""

import pandas as pd
from typing import Dict


class AcceptanceTest:
    """Run acceptance tests for model deployment."""
    
    def __init__(self, thresholds: Dict):
        """
        Initialize acceptance tests.
        
        Args:
            thresholds: Dict of metric names to minimum acceptable values
        """
        self.thresholds = thresholds
    
    def run_test(self, metrics: Dict) -> bool:
        """
        Run acceptance tests.
        
        Args:
            metrics: Dict of computed metrics
            
        Returns:
            True if all metrics pass thresholds
        """
        passed = True
        
        for metric, threshold in self.thresholds.items():
            if metric in metrics:
                if metrics[metric] < threshold:
                    print(f"FAIL: {metric} = {metrics[metric]:.4f} < {threshold}")
                    passed = False
                else:
                    print(f"PASS: {metric} = {metrics[metric]:.4f} >= {threshold}")
            else:
                print(f"WARNING: {metric} not in metrics")
        
        return passed
    
    def generate_report(self, metrics: Dict) -> pd.DataFrame:
        """Generate acceptance test report."""
        rows = []
        
        for metric, threshold in self.thresholds.items():
            if metric in metrics:
                rows.append({
                    'metric': metric,
                    'value': metrics[metric],
                    'threshold': threshold,
                    'status': 'PASS' if metrics[metric] >= threshold else 'FAIL'
                })
        
        return pd.DataFrame(rows)
