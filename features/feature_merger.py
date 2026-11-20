"""Feature merging utilities."""

import pandas as pd
import numpy as np
from typing import Dict, List


class FeatureMerger:
    """Merge features from multiple sources."""
    
    def __init__(self):
        pass
    
    def merge_on_columns(
        self,
        dataframes: List[pd.DataFrame],
        on: List[str],
        how: str = 'left'
    ) -> pd.DataFrame:
        """Merge multiple dataframes on specified columns."""
        result = dataframes[0]
        
        for df in dataframes[1:]:
            result = result.merge(df, on=on, how=how)
        
        return result
    
    def join_by_location(
        self,
        df1: pd.DataFrame,
        df2: pd.DataFrame,
        lat_col: str = 'latitude',
        lon_col: str = 'longitude',
        tolerance_km: float = 1.0
    ) -> pd.DataFrame:
        """Join by approximate location."""
        # Use grid cells for approximate matching
        grid_size = tolerance_km / 111.0
        
        df1 = df1.copy()
        df2 = df2.copy()
        
        df1['lat_grid'] = (df1[lat_col] / grid_size).round()
        df1['lon_grid'] = (df1[lon_col] / grid_size).round()
        
        df2['lat_grid'] = (df2[lat_col] / grid_size).round()
        df2['lon_grid'] = (df2[lon_col] / grid_size).round()
        
        return df1.merge(df2, on=['lat_grid', 'lon_grid'], how='left')
