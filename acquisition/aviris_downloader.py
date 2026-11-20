import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
from bs4 import BeautifulSoup


class AVIRISDownloader:    
    AVIRIS_URL = "https://aviris.jpl.nasa.gov/cgi-bin/flights.cgi"
    
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def search_flights(
        self,
        year: int,
        state: Optional[str] = None
    ) -> List[Dict]:
        response = requests.get(self.AVIRIS_URL)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        flights = []
        
        return flights
