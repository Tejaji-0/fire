"""Label generation for fire prediction."""

import pandas as pd
import numpy as np
from typing import Dict


class LabelGenerator:
    """Generate training labels for fire prediction."""
    
    def __init__(
        self,
        time_horizon_days: int = 7,
        spatial_buffer_km: float = 10.0
    ):
        self.time_horizon = time_horizon_days
        self.spatial_buffer = spatial_buffer_km
    
    def generate_binary_labels(
        self,
        sample_dates: pd.DataFrame,
        fire_occurrences: pd.DataFrame
    ) -> pd.DataFrame:
        """Generate binary fire occurrence labels."""
        df = sample_dates.copy()
        df['label'] = 0
        
        for idx, row in df.iterrows():
            fires_in_window = fire_occurrences[
                (fire_occurrences['date'] >= row['date']) &
                (fire_occurrences['date'] <= row['date'] + pd.Timedelta(days=self.time_horizon))
            ]
            
            if len(fires_in_window) > 0:
                df.loc[idx, 'label'] = 1
        
        return df
