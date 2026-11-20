"""Incident history features."""

import pandas as pd
import numpy as np


class IncidentHistoryFeatures:
    """Calculate incident history features."""
    
    def __init__(self):
        pass
    
    def historical_fire_count(
        self,
        df: pd.DataFrame,
        lat: float,
        lon: float,
        radius_km: float = 25,
        years_back: int = 5
    ) -> int:
        """Count historical fires near location."""
        mask = (
            (df['latitude'] - lat).abs() < radius_km / 111.0) &
            (df['longitude'] - lon).abs() < radius_km / (111.0 * np.cos(np.radians(lat)))
        )
        return mask.sum()
    
    def days_since_last_fire(
        self,
        df: pd.DataFrame,
        current_date: pd.Timestamp,
        lat: float,
        lon: float,
        radius_km: float = 25
    ) -> float:
        """Days since last fire in area."""
        nearby_fires = df[
            (df['latitude'] - lat).abs() < radius_km / 111.0) &
            (df['longitude'] - lon).abs() < radius_km / (111.0 * np.cos(np.radians(lat)))
        ]
        
        if len(nearby_fires) == 0:
            return np.inf
        
        last_fire = nearby_fires['date'].max()
        return (current_date - last_fire).days
    
    def fire_frequency_trend(self, df, years=[1, 3, 5]):
        """Fire frequency trend over multiple periods."""
        trends = {}
        for year in years:
            count = len(df[df['date'] >= (df['date'].max() - pd.Timedelta(days=365*year))])
            trends[f'fires_{year}yr'] = count / year
        return trends
