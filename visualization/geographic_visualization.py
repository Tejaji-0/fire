"""Geographic visualization."""

import matplotlib.pyplot as plt
import geopandas as gpd
from shapely.geometry import Point


def plot_fire_points(
    fires_df,
    world_map='world',
    color_by='size',
    ax=None
):
    """Plot fire points on map."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(12, 8))
    
    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(
        fires_df,
        geometry=gpd.points_from_xy(fires_df.longitude, fires_df.latitude),
        crs="EPSG:4326"
    )
    
    gdf.plot(ax=ax, column=color_by, legend=True, markersize=20)
    
    return ax


def plot_density_heatmap(
    df,
    lon_col='longitude',
    lat_col='latitude',
    gridsize=50
):
    """Plot density heatmap of fire locations."""
    fig, ax = plt.subplots(figsize=(12, 8))
    
    hb = ax.hexbin(
        df[lon_col],
        df[lat_col],
        gridsize=gridsize,
        cmap='YlOrRd'
    )
    
    plt.colorbar(hb, label='Count')
    ax.set_xlabel('Longitude')
    ax.set_ylabel('Latitude')
    ax.set_title('Fire Density')
    
    return fig
