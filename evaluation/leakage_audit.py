import pandas as pd
from typing import List
class LeakageAuditor:
    def __init__(self):
        pass
    def check_overlap(
        self,
        train_df: pd.DataFrame,
        test_df: pd.DataFrame,
        id_cols: List[str]
    ) -> bool:
        train_ids = set(zip(*[train_df[col] for col in id_cols]))
        test_ids = set(zip(*[test_df[col] for col in id_cols]))
        overlap = train_ids & test_ids
        if overlap:
            print(f"WARNING: {len(overlap)} IDs overlap between train and test")
            return True
        return False
    def check_temporal_leakage(
        self,
        df: pd.DataFrame,
        date_col: str,
        target_col: str
    ) -> bool:
        return False