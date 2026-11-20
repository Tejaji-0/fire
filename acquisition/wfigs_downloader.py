"""WFIGS (Wildland Fire Interagency Geospatial Services) data downloader.

Downloads wildfire incident data from IRWIN/ICS systems
via the WFIGS GeoServer API.

Reference: https://www.nwcg.gov/publications/pms936
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point

from .download_manager import DownloadManager, DownloadTask


class WFIGSDownloader:
    """
    Download wildfire incident data from WFIGS.
    
    Supports:
        - Current year active incidents
        - Historical incident archives
        - Perimeter and point locations
        - Filter by size and containment
    """
    
    WFIGS_URL = "https://services3.arcgis.com/T4QMspbfLrg3TCDY/arcgis/rest/services"
    
    ACTIVE_FIRES_SERVICE = "Current_WildlandFire_Perimeters/FeatureServer/0"
    HISTORICAL_PERIMETERS = "Historic_Geomac_Perimeters_2012_2017/FeatureServer/0"
    
    def __init__(self, output_dir: Path, cache_dir: Optional[Path] = None):
        """
        Initialize WFIGS downloader.
        
        Args:
            output_dir: Directory for downloaded data
            cache_dir: Cache directory (optional)
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.manager = DownloadManager(cache_dir=cache_dir)
        self.logger = logging.getLogger(__name__)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WildfirePrediction/1.0 (Research)'
        })
    
    def query_features(
        self,
        service: str,
        where: str = "1=1",
        out_fields: str = "*",
        geometry: Optional[Dict] = None,
        return_geometry: bool = True,
        result_offset: int = 0
    ) -> Dict:
        """
        Query WFIGS ArcGIS REST service.
        
        Args:
            service: Service endpoint
            where: SQL WHERE clause
            out_fields: Fields to return
            geometry: Spatial filter
            return_geometry: Include geometry
            result_offset: Pagination offset
            
        Returns:
            GeoJSON FeatureCollection
        """
        url = f"{self.WFIGS_URL}/{service}/query"
        
        params = {
            'f': 'geojson',
            'where': where,
            'outFields': out_fields,
            'returnGeometry': str(return_geometry).lower(),
            'resultOffset': result_offset,
            'resultRecordCount': 1000
        }
        
        if geometry:
            params['geometry'] = json.dumps(geometry)
            params['geometryType'] = 'esriGeometryEnvelope'
            params['spatialRel'] = 'esriSpatialRelIntersects'
        
        response = self.session.get(url, params=params, timeout=60)
        response.raise_for_status()
        
        return response.json()
    
    def download_active_fires(
        self,
        min_acres: float = 100.0,
        state_filter: Optional[str] = None
    ) -> gpd.GeoDataFrame:
        """
        Download currently active fires from WFIGS.
        
        Args:
            min_acres: Minimum fire size (acres)
            state_filter: Filter by state abbreviation
            
        Returns:
            GeoDataFrame with fire perimeters
        """
        where_clause = f"GISAcres >= {min_acres}"
        if state_filter:
            where_clause += f" AND State = '{state_filter}'"
        
        features = []
        offset = 0
        
        while True:
            result = self.query_features(
                self.ACTIVE_FIRES_SERVICE,
                where=where_clause,
                result_offset=offset
            )
            
            batch = result.get('features', [])
            if not batch:
                break
            
            features.extend(batch)
            offset += len(batch)
            
            if len(batch) < 1000:
                break
        
        if not features:
            return gpd.GeoDataFrame()
        
        gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
        
        # Save to file
        output_file = self.output_dir / "wfigs_active_fires.geojson"
        gdf.to_file(output_file, driver="GeoJSON")
        self.logger.info(f"Saved {len(gdf)} active fires to {output_file}")
        
        return gdf
    
    def download_historical_perimeters(
        self,
        start_date: datetime,
        end_date: datetime,
        min_acres: float = 1000.0
    ) -> gpd.GeoDataFrame:
        """
        Download historical fire perimeters.
        
        Args:
            start_date: Start date
            end_date: End date
            min_acres: Minimum fire size
            
        Returns:
            GeoDataFrame with historical perimeters
        """
        date_fmt = "%Y-%m-%d"
        where_clause = (
            f"poly_DateCurrent >= '{start_date.strftime(date_fmt)}' "
            f"AND poly_DateCurrent <= '{end_date.strftime(date_fmt)}' "
            f"AND poly_Acres >= {min_acres}"
        )
        
        features = []
        offset = 0
        
        while True:
            result = self.query_features(
                self.HISTORICAL_PERIMETERS,
                where=where_clause,
                result_offset=offset
            )
            
            batch = result.get('features', [])
            if not batch:
                break
            
            features.extend(batch)
            offset += len(batch)
            
            if len(batch) < 1000:
                break
        
        if not features:
            return gpd.GeoDataFrame()
        
        gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
        
        # Standardize column names
        column_mapping = {
            'poly_IncidentName': 'name',
            'poly_Acres': 'acres',
            'poly_DateCurrent': 'date'
        }
        gdf = gdf.rename(columns=column_mapping)
        
        # Parse dates
        if 'date' in gdf.columns:
            gdf['date'] = pd.to_datetime(gdf['date'])
        
        # Save
        output_file = self.output_dir / "wfigs_historical.geojson"
        gdf.to_file(output_file, driver="GeoJSON")
        self.logger.info(f"Saved {len(gdf)} historical fires to {output_file}")
        
        return gdf
