"""Cloud and quality masking for satellite data."""

import numpy as np
import pandas as pd
from typing import Dict, Optional


class CloudMasker:
    """Apply cloud and quality masks to satellite data."""
    
    # Standard QA bit flags
    MODIS_CLOUD_BITS = {
        'cloud': 2,
        'mixed_cloud': 1,
        'shadow': 4,
        'adjacent': 16
    }
    
    def __init__(self):
        """Initialize cloud masker."""
        pass
    
    def mask_modis_qa(self, qa_array: np.ndarray) -> np.ndarray:
        """Apply MODIS QA mask. Returns True for clear pixels."""
        cloud_bit = 1 << self.MODIS_CLOUD_BITS['cloud']
        shadow_bit = 1 << self.MODIS_CLOUD_BITS['shadow']
        
        mask = (qa_array & cloud_bit) == 0
        mask &= (qa_array & shadow_bit) == 0
        
        return mask
    
    def mask_landsat_fmask(self, qa_band: np.ndarray) -> np.ndarray:
        """Apply Landsat Fmask."""
        clear = np.ones_like(qa_band, dtype=bool)
        
        for bit in [1, 2, 3]:
            clear &= (qa_band & (1 << bit)) == 0
        
        return clear
    
    def gap_fill(self, series: pd.Series, max_gap: int = 5) -> pd.Series:
        """Fill small gaps in time series."""
        filled = series.fillna(method='ffill', limit=max_gap)
        filled = filled.fillna(method='bfill', limit=max_gap)
        return filled
