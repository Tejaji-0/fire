"""Data quality assessment and validation."""

import pandas as pd
import numpy as np
from typing import Dict


class DataQuality:
    """Assess and report data quality."""
    
    def __init__(self, df: pd.DataFrame):
        self.df = df
    
    def completeness_report(self) -> Dict:
        """Generate completeness report."""
        report = {}
        for col in self.df.columns:
            missing = self.df[col].isna().sum()
            report[col] = {
                'missing': int(missing),
                'missing_pct': float(missing / len(self.df) * 100),
                'type': str(self.df[col].dtype)
            }
        return report
    
    def outliers_report(self) -> Dict:
        """Identify numeric outliers."""
        report = {}
        
        for col in self.df.select_dtypes(include=[np.number]).columns:
            q1 = self.df[col].quantile(0.25)
            q3 = self.df[col].quantile(0.75)
            iqr = q3 - q1
            
            outliers = self.df[
                (self.df[col] < q1 - 1.5 * iqr) |
                (self.df[col] > q3 + 1.5 * iqr)
            ]
            
            report[col] = {
                'outlier_count': len(outliers),
                'outlier_pct': len(outliers) / len(self.df) * 100,
                'min': float(self.df[col].min()),
                'max': float(self.df[col].max())
            }
        
        return report
