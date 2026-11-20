"""FIRMS (Fire Information for Resource Management System) downloader.

Downloads active fire detections from MODIS and VIIRS instruments.

References:
    - https://firms.modaps.eosdis.nasa.gov/
    - Kaufman et al. (1998) MODIS fire detection algorithm
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Union
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

from .download_manager import DownloadManager, DownloadTask


class FIRMSDownloader:
    """
    Download active fire detections from NASA FIRMS.
    
    Data sources:
        - MODIS C6.1: 1km resolution, Terra and Aqua
        - VIIRS VNP14IMG & VNP14IMG_NRT: 375m resolution
        - VIIRS VJ114IMG: JPSS-1 (NOAA-20)
    """
    
    FIRMS_API_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    
    DATASETS = {
        'modis': 'MODIS_NRT',           # Near Real-Time
        'modis_archive': 'MODIS_SP',    # Standard Processing
        'viirs': 'VIIRS_NOAA20_NRT',
        'viirs_archive': 'VIIRS_NOAA20_SP',
        'viirs_j1': 'VIIRS_SNPP_NRT',
        'viirs_j1_archive': 'VIIRS_SNPP_SP'
    }
    
    def __init__(self, api_key: str, output_dir: Path):
        """
        Initialize FIRMS downloader.
        
        Args:
            api_key: NASA Earthdata API key (get from https://firms.modaps.eosdis.nasa.gov/api/)
            output_dir: Directory for downloaded data
        """
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.manager = DownloadManager()
        self.logger = logging.getLogger(__name__)
    
    def download_area(
        self,
        bbox: Tuple[float, float, float, float],
        dataset: str = 'viirs',
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        days: int = 7
    ) -> pd.DataFrame:
        """
        Download fire detections within bounding box.
        
        Args:
            bbox: (min_lon, min_lat, max_lon, max_lat)
            dataset: Data source (modis, viirs, modis_archive, etc.)
            start_date: Start date (default: today - days)
            end_date: End date (default: today)
            days: Number of days to download (if start_date not specified)
            
        Returns:
            DataFrame with fire detections
        """
        if dataset not in self.DATASETS:
            raise ValueError(f"Unknown dataset: {dataset}")
        
        # Set dates
        if end_date is None:
            end_date = datetime.now()
        if start_date is None:
            start_date = end_date - timedelta(days=days)
        
        dataset_code = self.DATASETS[dataset]
        
        # Build URL
        bbox_str = ','.join(map(str, bbox))
        url = (
            f"{self.FIRMS_API_URL}/{self.api_key}/{dataset_code}/"
            f"{bbox_str}/{start_date.strftime('%Y-%m-%d')}..{end_date.strftime('%Y-%m-%d')}"
        )
        
        output_file = (
            self.output_dir /
            f"firms_{dataset}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
        )
        
        # Download
        task = DownloadTask(
            url=url,
            output_path=output_file,
            description=f"FIRMS {dataset} data"
        )
        
        result = self.manager.download_file(task)
        
        if result['status'] != 'success':
            raise RuntimeError(f"Download failed: {result.get('error')}")
        
        # Parse CSV
        df = pd.read_csv(output_file)
        
        # Convert to GeoDataFrame
        if 'longitude' in df.columns and 'latitude' in df.columns:
            geometry = [Point(xy) for xy in zip(df['longitude'], df['latitude'])]
            gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")
        else:
            gdf = df
        
        # Parse acquisition time if present
        if 'acq_date' in gdf.columns:
            gdf['acq_date'] = pd.to_datetime(gdf['acq_date'])
        
        self.logger.info(f"Downloaded {len(gdf)} detections from FIRMS {dataset}")
        
        return gdf
    
    def get_confidence_mask(self, df: pd.DataFrame, min_confidence: int = 30) -> pd.Series:
        """
        Get mask for high-confidence detections.
        
        MODIS: confidence 0-100 (recommended: >= 30)
        VIIRS: confidence 'l', 'n', 'h' (low/nominal/high)
        
        Args:
            df: Fire detections DataFrame
            min_confidence: Minimum confidence threshold
            
        Returns:
            Boolean mask
        """
        if 'confidence' not in df.columns:
            return pd.Series([True] * len(df))
        
        conf = df['confidence']
        
        # Handle VIIRS categorical confidence
        if conf.dtype == object:
            return conf.isin(['n', 'h', 'nominal', 'high'])
        
        # Handle MODIS numeric confidence
        return conf >= min_confidence
    
    def download_multiple_days(
        self,
        bbox: Tuple[float, float, float, float],
        dataset: str = 'viirs',
        days: int = 30,
        min_confidence: int = 30
    ) -> pd.DataFrame:
        """
        Download multiple days of detections and concatenate.
        
        Args:
            bbox: Bounding box
            dataset: Data source
            days: Number of days
            min_confidence: Confidence threshold
            
        Returns:
            Combined DataFrame
        """
        # Download in chunks (FIRMS has 10-day limit for some queries)
        all_data = []
        end_date = datetime.now()
        
        for i in range(0, days, 10):
            chunk_days = min(10, days - i)
            chunk_end = end_date - timedelta(days=i)
            chunk_start = chunk_end - timedelta(days=chunk_days)
            
            try:
                df = self.download_area(
                    bbox=bbox,
                    dataset=dataset,
                    start_date=chunk_start,
                    end_date=chunk_end
                )
                all_data.append(df)
            except Exception as e:
                self.logger.warning(f"Failed to download {chunk_start}-{chunk_end}: {e}")
        
        if not all_data:
            return pd.DataFrame()
        
        combined = pd.concat(all_data, ignore_index=True)
        
        # Filter by confidence
        mask = self.get_confidence_mask(combined, min_confidence)
        filtered = combined[mask].copy()
        
        self.logger.info(f"Combined {len(filtered)} high-confidence detections")
        
        return filtered
