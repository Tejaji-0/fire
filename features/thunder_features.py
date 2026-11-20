"""Thunderstorm and lightning features."""

import pandas as pd
import numpy as np


class ThunderFeatures:
    """Calculate thunderstorm and lightning features."""
    
    def __init__(self):
        pass
    
    def lightning_strike_count(
        self,
        df: pd.DataFrame,
        lat: float,
        lon: float,
        radius_km: float = 20,
        days: int = 3
    ) -> int:
        """Count lightning strikes near location."""
        # Filter by time
        mask = (
            (df['latitude'] - lat).abs() < radius_km / 111.0) &
            (df['longitude'] - lon).abs() < radius_km / (111.0 * np.cos(np.radians(lat)))
        )
        return mask.sum()
    
    def thunderstorm_frequency(
        self,
        df: pd.DataFrame,
        days: int = 30
    ) -> pd.DataFrame:
        """Calculate thunderstorm frequency."""
        df = df.copy()
        df['has_storm'] = df['weather_type'].str.contains('TS', na=False)
        
        return df.groupby('location')['has_storm'].rolling(days).sum().reset_index()
    
    def dry_thunderstorm_risk(self, lightning_count, precipitation_24h, rh):
        """Calculate dry thunderstorm ignition risk."""
        dry_factor = 1 if precipitation_24h < 2.5 else 0
        return lightning_count * dry_factor * (1 - rh / 100)
