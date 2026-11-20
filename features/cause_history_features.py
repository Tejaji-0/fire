"""Cause history features."""

import pandas as pd
import numpy as np


class CauseHistoryFeatures:
    """Features related to historical fire causes."""
    
    def cause_frequency_by_county(
        self,
        df: pd.DataFrame,
        county_fips: str
    ) -> pd.Series:
        """Get fire cause frequency for county."""
        county_fires = df[df['county_fips'] == county_fips]
        return county_fires['cause'].value_counts(normalize=True)
    
    def lightning_cause_probability(self, df, lat, lon, radius_km=50):
        """Historical probability of lightning-caused fires."""
        nearby = df[
            (df['latitude'] - lat).abs() < radius_km / 111.0) &
            (df['longitude'] - lon).abs() < radius_km / (111.0 * np.cos(np.radians(lat)))
        ]
        
        lightning_fires = (nearby['cause'] == 'Lightning').sum()
        total = len(nearby)
        
        return lightning_fires / total if total > 0 else 0.0
    
    def human_cause_density(self, df, lat, lon, radius_km=25, years=5):
        """Density of human-caused fires."""
        recent = df[
            df['date'] >= (df['date'].max() - pd.Timedelta(days=365*years))
        ]
        
        human_causes = ['Equipment Use', 'Debris Burning', 'Campfire', 'Arson']
        nearby = recent[
            (recent['latitude'] - lat).abs() < radius_km / 111.0) &
            (recent['longitude'] - lon).abs() < radius_km / (111.0 * np.cos(np.radians(lat)))
        ]
        
        human_fires = nearby[nearby['cause'].isin(human_causes)]
        return len(human_fires) / (np.pi * radius_km**2 * years)
