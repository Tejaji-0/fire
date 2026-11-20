"""Raster data processing utilities."""

import numpy as np
import rasterio
from typing import Tuple, Optional


def read_raster_subset(
    filepath: str,
    window: Optional[Tuple] = None
) -> Tuple[np.ndarray, dict]:
    """
    Read subset of raster file.
    
    Returns:
        Tuple of (data, profile)
    """
    with rasterio.open(filepath) as src:
        if window:
            data = src.read(window=window)
        else:
            data = src.read()
        profile = src.profile
    
    return data, profile


def compute_zonal_statistics(
    raster_path: str,
    geometries: list,
    stats: list = ['mean', 'std', 'min', 'max']
) -> list:
    """Compute zonal statistics."""
    from rasterio.mask import mask
    
    results = []
    
    with rasterio.open(raster_path) as src:
        for geom in geometries:
            try:
                out_image, _ = mask(src, [geom], crop=True)
                out_image = out_image[0]
                out_image = out_image[out_image != src.nodata]
                
                if len(out_image) == 0:
                    stat_dict = {s: np.nan for s in stats}
                else:
                    stat_dict = {
                        'mean': np.mean(out_image),
                        'std': np.std(out_image),
                        'min': np.min(out_image),
                        'max': np.max(out_image),
                        'count': len(out_image)
                    }
                
                results.append({k: v for k, v in stat_dict.items() if k in stats})
            except:
                results.append({s: np.nan for s in stats})
    
    return results
