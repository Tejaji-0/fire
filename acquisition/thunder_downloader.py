"""ISD (Integrated Surface Database) thunderstorm/downburst downloader.

Downloads severe weather reports and lighting data.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd


class ThunderDownloader:
    """Download severe weather and lightning data."""
    
    NOAA_ISD_URL = "https://www.ncei.noaa.gov/data/global-hourly/access"
    
    EVENT_TYPES = {
        'TS': 'Thunderstorm',
        'TSRA': 'Thunderstorm with rain',
        'TSDZ': 'Thunderstorm with drizzle',
        'TSNO': 'Thunderstorm with snow',
        'TSHR': 'Thunder shower',
        'DS': 'Dust storm',
        'DU': 'Dust',
        'BLSN': 'Blowing snow'
    }
    
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def download_isd_data(
        self,
        station_id: str,
        year: int
    ) -> Optional[pd.DataFrame]:
        """
        Download ISD data for a station.
        
        Args:
            station_id: Station ID (e.g., '722530-12921')
            year: Year
            
        Returns:
            DataFrame with weather data
        """
        url = f"{self.NOAA_ISD_URL}/{year}/{station_id}.csv"
        
        try:
            df = pd.read_csv(url)
            return df
        except Exception as e:
            self.logger.error(f"Failed to download ISD: {e}")
            return None
    
    def extract_thunderstorm_reports(
        self,
        df: pd.DataFrame
    ) -> pd.DataFrame:
        """Extract thunderstorm events from ISD data."""
        # Look for thunderstorm indicators
        thunder_mask = df['REPORT_TYPE'].str.contains('TS', na=False)
        return df[thunder_mask].copy()
