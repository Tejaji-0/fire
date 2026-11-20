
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
    WFIGS_URL = "https://services3.arcgis.com/T4QMspbfLrg3TCDY/arcgis/rest/services"
    ACTIVE_FIRES_SERVICE = "Current_WildlandFire_Perimeters/FeatureServer/0"
    HISTORICAL_PERIMETERS = "Historic_Geomac_Perimeters_2012_2017/FeatureServer/0"
    def __init__(self, output_dir: Path, cache_dir: Optional[Path] = None):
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
        column_mapping = {
            'poly_IncidentName': 'name',
            'poly_Acres': 'acres',
            'poly_DateCurrent': 'date'
        }
        gdf = gdf.rename(columns=column_mapping)
        if 'date' in gdf.columns:
            gdf['date'] = pd.to_datetime(gdf['date'])
        output_file = self.output_dir / "wfigs_historical.geojson"
        gdf.to_file(output_file, driver="GeoJSON")
        self.logger.info(f"Saved {len(gdf)} historical fires to {output_file}")
        return gdf