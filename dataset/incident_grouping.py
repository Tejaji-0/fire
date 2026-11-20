import pandas as pd
import numpy as np
from typing import Dict, List
class IncidentGrouper:
    def group_by_spatial_proximity(
        self,
        df: pd.DataFrame,
        distance_km: float = 25.0
    ) -> pd.DataFrame:
        from sklearn.cluster import DBSCAN
        from math import radians, cos
        coords = np.radians(df[['latitude', 'longitude']].values)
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
        df = df.copy()
        df['complex_group'] = df['incident_name'].str.extract(r'([A-Z]+)')
        return df