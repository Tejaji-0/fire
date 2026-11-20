import pandas as pd
import numpy as np
from typing import Generator, Tuple
class RollingOOF:
    def __init__(
        self,
        df: pd.DataFrame,
        date_col: str = 'date',
        window_days: int = 365,
        gap_days: int = 30
    ):
        self.df = df.copy()
        self.date_col = date_col
        self.window_days = window_days
        self.gap_days = gap_days
        self.df[date_col] = pd.to_datetime(self.df[date_col])
        self.min_date = self.df[date_col].min()
        self.max_date = self.df[date_col].max()
    def generate_folds(
        self
    ) -> Generator[Tuple[pd.DataFrame, pd.DataFrame], None, None]:
        current_date = self.min_date + pd.Timedelta(days=self.window_days)
        while current_date < self.max_date:
            train_end = current_date
            train_start = current_date - pd.Timedelta(days=self.window_days)
            train = self.df[
                (self.df[self.date_col] >= train_start) &
                (self.df[self.date_col] < train_end)
            ]
            test_start = train_end + pd.Timedelta(days=self.gap_days)
            test_end = test_start + pd.Timedelta(days=30)
            test = self.df[
                (self.df[self.date_col] >= test_start) &
                (self.df[self.date_col] < test_end)
            ]
            if len(train) > 0 and len(test) > 0:
                yield train, test
            current_date += pd.Timedelta(days=30)