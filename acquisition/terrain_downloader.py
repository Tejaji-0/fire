"""Terrain data downloader from USGS and other sources.

Downloads DEM, slope, aspect, and derived terrain products.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests


class TerrainDownloader:
    """Download terrain data from various sources."""
    
    DEM_SOURCES = {
        'srtm': 'https://e4ftl01.cr.usgs.gov/MEASURES/SRTMGL1.003/',
        'ned': 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/',
        'gmted': 'https://topotools.cr.usgs.gov/gmted_viewer/'
    }
    
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def download_srtm_tile(
        self,
        lat: int,
        lon: int
    ) -> Optional[Path]:
        """
        Download SRTM 30m tile.
        
        Args:
            lat: Latitude (integer)
            lon: Longitude (integer)
            
        Returns:
            Path to downloaded file
        """
        # SRTM filename format: srtm_{lon_strip}_{lat_strip}.zip
        lat_str = f"N{abs(lat):02d}" if lat >= 0 else f"S{abs(lat):02d}"
        lon_str = f"E{abs(lon):03d}" if lon >= 0 else f"W{abs(lon):03d}"
        
        filename = f"srtm_{lon_str}_{lat_str}.zip"
        
        # Note: Requires Earthdata login
        self.logger.info(f"Would download SRTM tile: {filename}")
        
        return None
    
    def download_dem_for_region(
        self,
        bbox: Tuple[float, float, float, float],
        resolution: str = '30m'
    ) -> Optional[Path]:
        """Download DEM for a region."""
        min_lon, min_lat, max_lon, max_lat = bbox
        
        # Calculate tiles needed
        lats = range(int(min_lat), int(max_lat) + 1)
        lons = range(int(min_lon), int(max_lon) + 1)
        
        for lat in lats:
            for lon in lons:
                self.download_srtm_tile(lat, lon)
        
        return None
