"""EMIT data downloader from NASA EARTHDATA.

Downloads EMIT Level 1B radiance and Level 2 reflectance.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests


class EMITDownloader:
    """Download EMIT hyperspectral data."""
    
    CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules"
    
    PRODUCT_TYPES = {
        'L1B_RAD': 'EMIT L1B At-Sensor Radiance',
        'L2A_RFL': 'EMIT L2A Surface Reflectance',
        'L2A_MASK': 'EMIT L2A Mask'
    }
    
    def __init__(self, token: str, output_dir: Path):
        self.token = token
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def search_granules(
        self,
        bbox: Tuple,
        start_date: datetime,
        end_date: datetime,
        product_type: str = 'L2A_RFL'
    ) -> List[Dict]:
        """Search CMR for EMIT granules."""
        params = {
            'collection_concept_id': 'C2408750690-LPCLOUD',
            'temporal': f"{start_date.isoformat()},{end_date.isoformat()}",
            'bounding_box': ','.join(map(str, bbox)),
            'page_size': 2000
        }
        
        headers = {'Authorization': f'Bearer {self.token}'}
        
        response = requests.get(
            self.CMR_URL,
            params=params,
            headers=headers
        )
        response.raise_for_status()
        
        data = response.json()
        granules = data.get('feed', {}).get('entry', [])
        
        return granules
