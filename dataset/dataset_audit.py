import pandas as pd
from typing import Dict
class DatasetAuditor:
    def __init__(self):
        pass
    def audit_balance(
        self,
        df: pd.DataFrame,
        target_col: str = 'label'
    ) -> Dict:
        counts = df[target_col].value_counts()
        total = len(df)
        return {
            'class_counts': counts.to_dict(),
            'class_props': (counts / total).to_dict(),
            'is_balanced': counts.min() / counts.max() > 0.3
        }
    def audit_leakage(
        self,
        df: pd.DataFrame,
        id_cols: List[str] = ['id', 'fire_id']
    ) -> Dict:
        duplicates = df.duplicated(subset=id_cols).sum()
        return {
            'duplicate_ids': int(duplicates),
            'has_leakage': duplicates > 0
        }
    def audit_feature_coverage(
        self,
        df: pd.DataFrame
    ) -> Dict:
        coverage = (1 - df.isnull().mean()).to_dict()
        return {
            'feature_coverage': coverage,
            'low_coverage_features': [k for k, v in coverage.items() if v < 0.5]
        }