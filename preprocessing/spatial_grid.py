"""Spatial grid generation and management.

Creates consistent spatial grids for aligning multi-source data.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from pyproj import Transformer
from typing import Tuple, Dict, Optional
from pathlib import Path


class SpatialGrid:
    """Manage spatial grids for wildfire prediction."""
    
    def __init__(
        self,
        bbox: Tuple[float, float, float, float],
        resolution: float = 0.01
    ):
        """
        Initialize spatial grid.
        
        Args:
            bbox: (min_lon, min_lat, max_lon, max_lat)
            resolution: Grid cell size in degrees
        """
        self.bbox = bbox
        self.resolution = resolution
        
        self.min_lon, self.min_lat, self.max_lon, self.max_lat = bbox
        
        # Create grid
        self.lon_edges = np.arange(self.min_lon, self.max_lon + resolution, resolution)
        self.lat_edges = np.arange(self.min_lat, self.max_lat + resolution, resolution)
        
        self.n_lon = len(self.lon_edges) - 1
        self.n_lat = len(self.lat_edges) - 1
    
    def get_cell_index(self, lon: float, lat: float) -> Tuple[int, int]:
        """Get grid cell indices for a coordinate."""
        lon_idx = int((lon - self.min_lon) / self.resolution)
        lat_idx = int((lat - self.min_lat) / self.resolution)
        return (lon_idx, lat_idx)
    
    def get_cell_center(self, lon_idx: int, lat_idx: int) -> Tuple[float, float]:
        """Get center coordinates of a grid cell."""
        lon = self.min_lon + (lon_idx + 0.5) * self.resolution
        lat = self.min_lat + (lat_idx + 0.5) * self.resolution
        return (lon, lat)
    
    def assign_to_grid(self, df: pd.DataFrame, lon_col: str, lat_col: str) -> pd.DataFrame:
        """Assign points in DataFrame to grid cells."""
        df = df.copy()
        
        indices = df.apply(
            lambda row: self.get_cell_index(row[lon_col], row[lat_col])
            if not pd.isna(row[lon_col]) and not pd.isna(row[lat_col])
            else (None, None),
            axis=1
        )
        
        df['grid_lon_idx'] = indices.apply(lambda x: x[0])
        df['grid_lat_idx'] = indices.apply(lambda x: x[1])
        
        return df
    
    def create_grid_cells(self) -> gpd.GeoDataFrame:
        """Create polygon grid cells as GeoDataFrame."""
        from shapely.geometry import box
        
        cells = []
        for i in range(self.n_lon):
            for j in range(self.n_lat):
                cell_bbox = (
                    self.lon_edges[i],
                    self.lat_edges[j],
                    self.lon_edges[i + 1],
                    self.lat_edges[j + 1]
                )
                cells.append({
                    'lon_idx': i,
                    'lat_idx': j,
                    'geometry': box(*cell_bbox),
                    'cell_id': f"{i}_{j}"
                })
        
        gdf = gpd.GeoDataFrame(cells, crs="EPSG:4326")
        return gdf
