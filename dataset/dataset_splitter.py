"""Dataset splitting utilities."""

import pandas as pd
import numpy as np
from typing import Tuple, Optional
from sklearn.model_selection import train_test_split


class DatasetSplitter:
    """Split datasets for training, validation, testing."""
    
    def split_temporal(
        self,
        df: pd.DataFrame,
        date_col: str = 'date',
        train_end: str = '2021-12-31',
        val_end: str = '2022-12-31'
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Split by temporal boundaries."""
        df[date_col] = pd.to_datetime(df[date_col])
        
        train = df[df[date_col] <= train_end]
        val = df[(df[date_col] > train_end) & (df[date_col] <= val_end)]
        test = df[df[date_col] > val_end]
        
        return train, val, test
    
    def split_geographic(
        self,
        df: pd.DataFrame,
        val_states: List[str],
        test_states: List[str],
        state_col: str = 'state'
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Split by geographic regions."""
        train = df[~df[state_col].isin(val_states + test_states)]
        val = df[df[state_col].isin(val_states)]
        test = df[df[state_col].isin(test_states)]
        
        return train, val, test
    
    def split_stratified(
        self,
        df: pd.DataFrame,
        target_col: str = 'label',
        test_size: float = 0.2,
        val_size: float = 0.2,
        random_state: int = 42
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Stratified split maintaining class balance."""
        # First split: train vs temp
        train, temp = train_test_split(
            df,
            test_size=test_size + val_size,
            stratify=df[target_col],
            random_state=random_state
        )
        
        # Second split: val vs test
        val, test = train_test_split(
            temp,
            test_size=test_size / (test_size + val_size),
            stratify=temp[target_col],
            random_state=random_state
        )
        
        return train, val, test
