"""Fire incident data cleaning."""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Optional


class IncidentCleaner:
    """Clean and standardize fire incident data."""
    
    def __init__(self, min_acres: float = 1.0):
        self.min_acres = min_acres
    
    def clean_size(self, df: pd.DataFrame, size_col: str = 'acres') -> pd.DataFrame:
        """Clean and filter by fire size."""
        df = df.copy()
        df[size_col] = df[size_col].replace('', np.nan).astype(float)
        df = df[df[size_col] >= self.min_acres]
        return df
    
    def clean_dates(
        self,
        df: pd.DataFrame,
        start_col: str = 'start_date',
        end_col: str = 'end_date'
    ) -> pd.DataFrame:
        """Standardize dates and filter invalid."""
        df = df.copy()
        
        df[start_col] = pd.to_datetime(df[start_col], errors='coerce')
        df[end_col] = pd.to_datetime(df[end_col], errors='coerce')
        
        # Remove rows with invalid dates
        df = df[df[start_col].notna() & (df[start_col].dt.year >= 1990)]
        
        # Remove negative durations
        df = df[(df[end_col] - df[start_col]).dt.days >= 0]
        
        return df
    
    def clean_coordinates(
        self,
        df: pd.DataFrame,
        lon_col: str = 'longitude',
        lat_col: str = 'latitude'
    ) -> pd.DataFrame:
        """Clean geographic coordinates."""
        df = df.copy()
        
        df[lon_col] = pd.to_numeric(df[lon_col], errors='coerce')
        df[lat_col] = pd.to_numeric(df[lat_col], errors='coerce')
        
        # Filter to Americas
        df = df[
            df[lon_col].between(-180, -50) &
            df[lat_col].between(15, 75)
        ]
        
        return df
    
    def clean_all(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply all cleaning steps."""
        df = self.clean_coordinates(df)
        df = self.clean_dates(df)
        df = self.clean_size(df)
        return df
