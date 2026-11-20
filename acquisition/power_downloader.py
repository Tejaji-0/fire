"""NASA POWER (Prediction of Worldwide Energy Resources) downloader.

Downloads meteorological data from NASA POWER API.

References:
    - https://power.larc.nasa.gov/
    - Stackhouse et al. (2018) NASA POWER
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import pandas as pd
import numpy as np
import requests
from shapely.geometry import Point
import geopandas as gpd


class POWERDownloader:
    """
    Download meteorological data from NASA POWER API.
    
    Provides:
        - Temperature, humidity, wind
        - Precipitation, radiation
        - Fuel moisture indices
    """
    
    BASE_URL = "https://power.larc.nasa.gov/api/temporal"
    
    COMMUNITY_MAP = {
        'ag': 'Agroclimatology',  # Agriculture
        're': 'Renewable Energy',
        'sb': 'Sustainable Buildings'
    }
    
    # Standard parameters for wildfire modeling
    WILDFIRE_PARAMS = {
        'T2M': 'Temperature at 2 meters',
        'T2MDEW': 'Dew/frost point at 2 meters',
        'T2MWET': 'Wet bulb temperature at 2 meters',
        'TS': 'Earth skin temperature',
        'QV2M': 'Specific humidity at 2 meters',
        'RH2M': 'Relative humidity at 2 meters',
        'PRECTOTCORR': 'Precipitation',
        'PS': 'Surface pressure',
        'WS10M': 'Wind speed at 10 meters',
        'WD10M': 'Wind direction at 10 meters',
        'WS50M': 'Wind speed at 50 meters',
        'WD50M': 'Wind direction at 50 meters'
    }
    
    def __init__(self, output_dir: Path):
        """
        Initialize POWER downloader.
        
        Args:
            output_dir: Directory for downloaded data
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WildfirePrediction/1.0 (Research)'
        })
    
    def get_daily_data(
        self,
        lat: float,
        lon: float,
        parameters: List[str],
        start_date: datetime,
        end_date: datetime,
        community: str = 'ag'
    ) -> pd.DataFrame:
        """
        Get daily meteorological data for a location.
        
        Args:
            lat: Latitude (-90 to 90)
            lon: Longitude (-180 to 180)
            parameters: List of parameter codes
            start_date: Start date
            end_date: End date
            community: Data community (ag, re, sb)
            
        Returns:
            DataFrame with daily data
        """
        url = f"{self.BASE_URL}/daily/point"
        
        params = {
            'parameters': ','.join(parameters),
            'community': community,
            'longitude': lon,
            'latitude': lat,
            'start': start_date.strftime('%Y%m%d'),
            'end': end_date.strftime('%Y%m%d'),
            'format': 'JSON'
        }
        
        response = self.session.get(url, params=params, timeout=120)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract metadata
        meta = data.get('properties', {}).get('parameter', {})
        
        # Convert to DataFrame
        if not meta:
            return pd.DataFrame()
        
        # Get dates and create DataFrame
        dates = list(meta[parameters[0]].keys())
        df_data = {'date': pd.to_datetime(dates)}
        
        for param in parameters:
            if param in meta:
                df_data[param] = [meta[param].get(d) for d in dates]
        
        df = pd.DataFrame(df_data)
        df['latitude'] = lat
        df['longitude'] = lon
        
        return df
    
    def get_wildfire_meteorology(
        self,
        lat: float,
        lon: float,
        start_date: datetime,
        end_date: datetime
    ) -> pd.DataFrame:
        """
        Get complete wildfire meteorological dataset.
        
        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date
            
        Returns:
            DataFrame with all wildfire-relevant parameters
        """
        params = list(self.WILDFIRE_PARAMS.keys())
        
        df = self.get_daily_data(
            lat=lat,
            lon=lon,
            parameters=params,
            start_date=start_date,
            end_date=end_date
        )
        
        # Calculate derived indices
        df = self._calculate_derived_indices(df)
        
        return df
    
    def _calculate_derived_indices(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate derived meteorological indices."""
        result = df.copy()
        
        # Temperature range
        if 'T2M' in result.columns:
            # Daily temperature range (approximation)
            pass  # Would need T2M_MAX and T2M_MIN
        
        # Vapor pressure deficit approximation
        if 'T2M' in result.columns and 'T2MDEW' in result.columns:
            # Simplified VPD calculation
            result['VPD_approx'] = np.maximum(
                0,
                0.6108 * np.exp(17.27 * result['T2M'] / (result['T2M'] + 237.3)) -
                0.6108 * np.exp(17.27 * result['T2MDEW'] / (result['T2MDEW'] + 237.3))
            )
        
        # Fire weather approximation (simplified)
        if 'T2M' in result.columns and 'RH2M' in result.columns:
            # Basic fire danger index (temperature * (100 - RH))
            result['fire_weather_index'] = result['T2M'] * (100 - result['RH2M'])
        
        return result
    
    def batch_download_locations(
        self,
        locations: List[Tuple[float, float]],
        start_date: datetime,
        end_date: datetime,
        output_prefix: str = "power"
    ) -> pd.DataFrame:
        """
        Download data for multiple locations.
        
        Args:
            locations: List of (lat, lon) tuples
            start_date: Start date
            end_date: End date
            output_prefix: Prefix for output file
            
        Returns:
            Combined DataFrame for all locations
        """
        all_data = []
        
        for i, (lat, lon) in enumerate(locations):
            try:
                self.logger.info(f"Downloading location {i+1}/{len(locations)}: ({lat}, {lon})")
                
                df = self.get_wildfire_meteorology(
                    lat=lat,
                    lon=lon,
                    start_date=start_date,
                    end_date=end_date
                )
                all_data.append(df)
                
                # Add delay to be polite to API
                import time
                time.sleep(1)
                
            except Exception as e:
                self.logger.error(f"Failed for ({lat}, {lon}): {e}")
        
        if not all_data:
            return pd.DataFrame()
        
        combined = pd.concat(all_data, ignore_index=True)
        
        # Save
        output_file = self.output_dir / f"{output_prefix}_{start_date.strftime('%Y%m%d')}.csv"
        combined.to_csv(output_file, index=False)
        self.logger.info(f"Saved data for {len(locations)} locations to {output_file}")
        
        return combined
