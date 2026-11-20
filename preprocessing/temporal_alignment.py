"""Temporal alignment for multi-source data.

Aligns time series from different sources to common temporal grid.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Tuple, Optional, Dict


class TemporalAligner:
    """Align temporal data from multiple sources."""
    
    def __init__(
        self,
        start_date: datetime,
        end_date: datetime,
        freq: str = 'D'
    ):
        """
        Initialize temporal aligner.
        
        Args:
            start_date: Start of temporal window
            end_date: End of temporal window
            freq: Pandas frequency string
        """
        self.start_date = start_date
        self.end_date = end_date
        self.freq = freq
        self.date_range = pd.date_range(start_date, end_date, freq=freq)
    
    def resample_to_grid(
        self,
        df: pd.DataFrame,
        date_col: str = 'date',
        method: str = 'ffill'
    ) -> pd.DataFrame:
        """
        Resample irregular time series to regular grid.
        
        Args:
            df: Input DataFrame with datetime column
            date_col: Name of date column
            method: Interpolation method
            
        Returns:
            Resampled DataFrame
        """
        df = df.copy()
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        
        # Reindex to date range
        df_aligned = df.reindex(self.date_range)
        
        # Interpolate
        if method == 'ffill':
            df_aligned = df_aligned.fillna(method='ffill')
        elif method == 'linear':
            df_aligned = df_aligned.interpolate(method='linear')
        
        df_aligned = df_aligned.reset_index()
        df_aligned = df_aligned.rename(columns={'index': date_col})
        
        return df_aligned
    
    def create_lookback_features(
        self,
        df: pd.DataFrame,
        columns: List[str],
        lookback_days: List[int] = [1, 7, 30, 90]
    ) -> pd.DataFrame:
        """Create lagged features for time series."""
        df = df.copy()
        
        for col in columns:
            for lag in lookback_days:
                df[f'{col}_lag{lag}d'] = df[col].shift(lag)
                df[f'{col}_mean{lag}d'] = df[col].rolling(window=lag).mean()
        
        return df
