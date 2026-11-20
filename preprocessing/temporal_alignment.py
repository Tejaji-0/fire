import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Tuple, Optional, Dict
class TemporalAligner:
    def __init__(
        self,
        start_date: datetime,
        end_date: datetime,
        freq: str = 'D'
    ):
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
        df = df.copy()
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        df_aligned = df.reindex(self.date_range)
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
        df = df.copy()
        for col in columns:
            for lag in lookback_days:
                df[f'{col}_lag{lag}d'] = df[col].shift(lag)
                df[f'{col}_mean{lag}d'] = df[col].rolling(window=lag).mean()
        return df