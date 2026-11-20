"""Spectral vegetation and burn indices calculator.

Implements standard indices used in vegetation and fire monitoring:
- NDVI: Vegetation health
- NBR: Burn severity
- MSI: Moisture stress
- NDMI/NDWI: Water content
- SAVI: Soil-adjusted vegetation
- EVI2: Enhanced vegetation (2-band)

References:
    - Gao (1996) NDWI
    - Key & Benson (2006) NBR
    - Huete (1988) SAVI
"""

import numpy as np
from typing import Dict


class SpectralIndices:
    """Calculate spectral indices from multispectral/hyperspectral data."""
    
    # Standard wavelengths for common bands
    WAVELENGTHS = {
        'red': 665,      'nir': 860,
        'swir1': 1650,   'swir2': 2200,
        'green': 560,    'blue': 490
    }
    
    @staticmethod
    def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """
        Normalized Difference Vegetation Index.
        Range: -1 to 1 (healthy vegetation ~0.3-0.8)
        """
        return (nir - red) / (nir + red + 1e-10)
    
    @staticmethod
    def nbr(nir: np.ndarray, swir2: np.ndarray) -> np.ndarray:
        """
        Normalized Burn Ratio.
        High values indicate healthy vegetation.
        Low values indicate recent burns.
        """
        return (nir - swir2) / (nir + swir2 + 1e-10)
    
    @staticmethod
    def ndmi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
        """
        Normalized Difference Moisture Index.
        Sensitive to canopy water content.
        """
        return (nir - swir1) / (nir + swir1 + 1e-10)
    
    @staticmethod
    def msi(swir1: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """
        Moisture Stress Index.
        Ratio of SWIR1 to NIR.
        """
        return swir1 / (nir + 1e-10)
    
    @staticmethod
    def savi(red: np.ndarray, nir: np.ndarray, L: float = 0.5) -> np.ndarray:
        """
        Soil Adjusted Vegetation Index.
        L=0.5 works for most vegetation densities.
        """
        return (1 + L) * (nir - red) / (nir + red + L + 1e-10)
    
    @staticmethod
    def evi2(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """
        Enhanced Vegetation Index (2-band).
        EVI2 = 2.5 * (NIR - Red) / (NIR + 2.4*Red + 1)
        """
        return 2.5 * (nir - red) / (nir + 2.4 * red + 1 + 1e-10)
    
    @staticmethod
    def ndwi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
        """
        Normalized Difference Water Index.
        Sensitive to water content in vegetation.
        """
        return (nir - swir1) / (nir + swir1 + 1e-10)
    
    @classmethod
    def calculate_all(cls, bands: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        """
        Calculate all standard indices.
        
        Args:
            bands: Dict with 'red', 'nir', 'swir1', 'swir2' keys
            
        Returns:
            Dict of calculated indices
        """
        results = {}
        
        if 'red' in bands and 'nir' in bands:
            results['ndvi'] = cls.ndvi(bands['red'], bands['nir'])
            results['savi'] = cls.savi(bands['red'], bands['nir'])
            results['evi2'] = cls.evi2(bands['red'], bands['nir'])
        
        if 'nir' in bands and 'swir2' in bands:
            results['nbr'] = cls.nbr(bands['nir'], bands['swir2'])
        
        if 'nir' in bands and 'swir1' in bands:
            results['ndmi'] = cls.ndmi(bands['nir'], bands['swir1'])
            results['ndwi'] = cls.ndwi(bands['nir'], bands['swir1'])
            results['msi'] = cls.msi(bands['swir1'], bands['nir'])
        
        return results


def detect_burns(nbr: np.ndarray, threshold: float = -0.25) -> np.ndarray:
    """
    Detect burned areas using NBR threshold.
    
    Args:
        nbr: NBR values
        threshold: Values below this are considered burned
        
    Returns:
        Boolean mask of burned pixels
    """
    return nbr < threshold


def classify_severity(nbr: np.ndarray) -> np.ndarray:
    """
    Classify burn severity from NBR values.
    
    Returns integer codes:
        0: Unburned (NBR > 0.1)
        1: Low severity (-0.1 to 0.1)
        2: Moderate (-0.25 to -0.1)
        3: High severity (NBR < -0.25)
    """
    severity = np.zeros_like(nbr, dtype=np.int8)
    severity[nbr < 0.1] = 1
    severity[nbr < -0.1] = 2
    severity[nbr < -0.25] = 3
    return severity
