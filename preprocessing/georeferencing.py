"""Georeferencing utilities for spatial data."""

import geopandas as gpd
import pandas as pd
from typing import Dict, List, Optional


def reproject_to_crs(gdf: gpd.GeoDataFrame, target_crs: str) -> gpd.GeoDataFrame:
    """Reproject GeoDataFrame to target CRS."""
    if gdf.crs is None:
        raise ValueError("GeoDataFrame has no CRS")
    return gdf.to_crs(target_crs)


def assign_county_state(
    df: pd.DataFrame,
    counties_gdf: gpd.GeoDataFrame,
    lon_col: str = 'longitude',
    lat_col: str = 'latitude'
) -> pd.DataFrame:
    """Assign county and state based on coordinates."""
    from shapely.geometry import Point
    
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df[lon_col], df[lat_col])],
        crs="EPSG:4326"
    )
    
    joined = gpd.sjoin(
        gdf,
        counties_gdf[['COUNTYFP', 'STATEFP', 'NAME', 'geometry']],
        how='left',
        predicate='within'
    )
    
    df = df.copy()
    df['county_fips'] = joined['COUNTYFP']
    df['state_fips'] = joined['STATEFP']
    df['county_name'] = joined['NAME']
    
    return df
