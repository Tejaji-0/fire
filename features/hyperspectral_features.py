"""Hyperspectral feature extraction."""

import pandas as pd
import numpy as np


class HyperspectralFeatures:
    """Extract features from hyperspectral data."""
    
    def __init__(self):
        pass
    
    def ndvi_trend(self, ndvi_series, window=7):
        """Calculate NDVI trend."""
        return ndvi_series.rolling(window).mean()
    
    def ndvi_change_rate(self, ndvi_series, days=7):
        """Rate of NDVI change."""
        return np.gradient(ndvi_series) / days
    
    def vegetation_stress_index(self, red_edge, nir):
        """Red edge NDVI for vegetation stress."""
        return (nir - red_edge) / (nir + red_edge + 1e-10)
    
    def moisture_stress(self, swir1, nir):
        """Moisture stress index."""
        return swir1 / (nir + 1e-10)
    
    def burn_severity(self, nbr_pre, nbr_post):
        """Calculate burn severity from NBR difference."""
        dnbr = nbr_pre - nbr_post
        
        severity = pd.cut(
            dnbr,
            bins=[-np.inf, -0.1, 0.1, 0.27, 0.66, np.inf],
            labels=['growth', 'unburned', 'low', 'moderate', 'high']
        )
        return severity
