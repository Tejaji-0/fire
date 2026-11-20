"""Opportunity sampling for training data."""

import pandas as pd
import numpy as np
from typing import List, Tuple, Optional


class OpportunitySampler:
    """Sample control locations avoiding spatial bias."""
    
    def __init__(
        self,
        spatial_buffer_km: float = 25.0,
        temporal_buffer_days: int = 30
    ):
        self.spatial_buffer = spatial_buffer_km
        self.temporal_buffer = temporal_buffer_days
    
    def create_spatial_buffer(self, lat: float, lon: float) -> tuple:
        """Create bounding box for spatial buffer."""
        lat_buffer = self.spatial_buffer / 111.0
        lon_buffer = self.spatial_buffer / (111.0 * np.cos(np.radians(lat)))
        
        return (lon - lon_buffer, lat - lat_buffer, lon + lon_buffer, lat + lat_buffer)
    
    def generate_control_samples(
        self,
        fire_samples: pd.DataFrame,
        candidate_locations: pd.DataFrame,
        ratio: float = 10.0
    ) -> pd.DataFrame:
        """Generate negative control samples."""
        n_controls = int(len(fire_samples) * ratio)
        
        excluded = set()
        
        for _, row in fire_samples.iterrows():
            buffer = self.create_spatial_buffer(row['latitude'], row['longitude'])
            
            nearby = candidate_locations[
                (candidate_locations['longitude'] >= buffer[0]) &
                (candidate_locations['longitude'] <= buffer[2]) &
                (candidate_locations['latitude'] >= buffer[1]) &
                (candidate_locations['latitude'] <= buffer[3])
            ]
            
            excluded.update(nearby.index)
        
        available = candidate_locations.drop(index=list(excluded))
        
        if len(available) < n_controls:
            n_controls = len(available)
        
        controls = available.sample(n=n_controls, random_state=42)
        controls['is_fire'] = 0
        
        return controls
