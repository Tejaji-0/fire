import pandas as pd
from typing import List
class Validator:
    @staticmethod
    def validate_columns(df: pd.DataFrame, required: List[str]) -> bool:
        missing = set(required) - set(df.columns)
        if missing:
            raise ValueError(f"Missing columns: {missing}")
        return True
    @staticmethod
    def validate_non_empty(df: pd.DataFrame) -> bool:
        if df.empty:
            raise ValueError("DataFrame is empty")
        return True
    @staticmethod
    def validate_range(value, min_val, max_val, name: str = "value"):
        if not (min_val <= value <= max_val):
            raise ValueError(f"{name} must be between {min_val} and {max_val}")
        return True