"""Incident grouping utilities."""

import pandas as pd
import numpy as np
from typing import Dict, List


class IncidentGrouper:
    """Group related fire incidents."""
    
    def group_by_spatial_proximity(
        self,
        df: pd.DataFrame,
        distance_km: float = 25.0
    ) -> pd.DataFrame:
        """Group incidents within spatial proximity."""
        from sklearn.cluster import DBSCAN
        from math import radians, cos
        
        # Convert to radians
        coords = np.radians(df[['latitude', 'longitude']].values)
        
        # Approximate epsilon in radians
        epsilon = distance_km / 6371.0
        
        clustering = DBSCAN(eps=epsilon, min_samples=1, metric='haversine')
        cluster_labels = clustering.fit_predict(coords)
        
        df = df.copy()
        df['spatial_group'] = cluster_labels
        
        return df
    
    def group_by_complex(
        self,
        df: pd.DataFrame,
        name_similarity_threshold: float = 0.8
    ) -> pd.DataFrame:
        """Group by fire complex name similarity."""
        # Group by incident name prefix
        df = df.copy()
        df['complex_group'] = df['incident_name'].str.extract(r'([A-Z]+)')
        
        return df
