"""Feature validation."""

import pandas as pd
import numpy as np
from typing import Dict, List


class FeatureValidator:
    """Validate feature quality."""
    
    def validate_collinearity(
        self,
        df: pd.DataFrame,
        threshold: float = 0.95
    ) -> List[str]:
        """Identify highly collinear features."""
        numeric_df = df.select_dtypes(include=[np.number])
        corr = numeric_df.corr()
        
        high_corr = []
        for i in range(len(corr.columns)):
            for j in range(i+1, len(corr.columns)):
                if abs(corr.iloc[i, j]) > threshold:
                    high_corr.append((corr.columns[i], corr.columns[j]))
        
        return high_corr
    
    def validate_missing(self, df: pd.DataFrame, threshold: float = 0.5) -> Dict:
        """Check for features with excessive missing values."""
        missing = df.isnull().mean()
        
        return {
            'high_missing': missing[missing > threshold].to_dict(),
            'total_missing': missing.sum()
        }
    
    def validate_feature_types(self, df: pd.DataFrame, expected: Dict) -> bool:
        """Validate feature types match expectations."""
        for col, dtype in expected.items():
            if col in df.columns:
                if not df[col].dtype == dtype:
                    return False
        return True
