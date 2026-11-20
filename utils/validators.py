"""Validation utilities."""

import pandas as pd
from typing import List


class Validator:
    """Validate data and parameters."""
    
    @staticmethod
    def validate_columns(df: pd.DataFrame, required: List[str]) -> bool:
        """Check if all required columns exist."""
        missing = set(required) - set(df.columns)
        
        if missing:
            raise ValueError(f"Missing columns: {missing}")
        
        return True
    
    @staticmethod
    def validate_non_empty(df: pd.DataFrame) -> bool:
        """Check if DataFrame is non-empty."""
        if df.empty:
            raise ValueError("DataFrame is empty")
        return True
    
    @staticmethod
    def validate_range(value, min_val, max_val, name: str = "value"):
        """Check if value is in valid range."""
        if not (min_val <= value <= max_val):
            raise ValueError(f"{name} must be between {min_val} and {max_val}")
        return True
