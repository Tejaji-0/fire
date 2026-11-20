"""Dataset builder."""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional


class DatasetBuilder:
    """Build training datasets from features."""
    
    def __init__(self):
        pass
    
    def build_training_set(
        self,
        features_df: pd.DataFrame,
        labels_df: pd.DataFrame,
        merge_key: str = 'id'
    ) -> pd.DataFrame:
        """Combine features and labels."""
        return features_df.merge(labels_df, on=merge_key, how='inner')
    
    def build_inference_set(
        self,
        features_df: pd.DataFrame
    ) -> pd.DataFrame:
        """Prepare inference dataset."""
        return features_df.copy()
    
    def add_temporal_features(
        self,
        df: pd.DataFrame,
        date_col: str = 'date'
    ) -> pd.DataFrame:
        """Add temporal features."""
        df = df.copy()
        df['year'] = df[date_col].dt.year
        df['month'] = df[date_col].dt.month
        df['day_of_year'] = df[date_col].dt.dayofyear
        df['day_of_week'] = df[date_col].dt.dayofweek
        return df

