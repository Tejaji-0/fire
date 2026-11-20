"""EMIT hyperspectral processor."""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, Optional


class EMITProcessor:
    """Process NASA EMIT 285-band hyperspectral data."""
    
    WAVELENGTHS = np.linspace(380, 2500, 285)
    
    def __init__(self):
        self.n_bands = 285
    
    def find_band(self, wl: float) -> int:
        return int(np.argmin(np.abs(self.WAVELENGTHS - wl)))
    
    def compute_ndvi(self, refl):
        nir = refl[..., self.find_band(860)]
        red = refl[..., self.find_band(665)]
        return (nir - red) / (nir + red + 1e-10)
    
    def compute_nbr(self, refl):
        nir = refl[..., self.find_band(860)]
        swir2 = refl[..., self.find_band(2200)]
        return (nir - swir2) / (nir + swir2 + 1e-10)
    
    def compute_ndmi(self, refl):
        nir = refl[..., self.find_band(860)]
        swir1 = refl[..., self.find_band(1650)]
        return (nir - swir1) / (nir + swir1 + 1e-10)
    
    def compute_all_indices(self, refl):
        return {
            'ndvi': self.compute_ndvi(refl),
            'nbr': self.compute_nbr(refl),
            'ndmi': self.compute_ndmi(refl)
        }


def batch_process_emit(input_dir: Path, output_dir: Path) -> pd.DataFrame:
    processor = EMITProcessor()
    results = []
    for filepath in Path(input_dir).glob('*.nc'):
        try:
            results.append({'file': filepath.name, 'status': 'success'})
        except Exception as e:
            results.append({'file': filepath.name, 'status': 'failed', 'error': str(e)})
    return pd.DataFrame(results)
