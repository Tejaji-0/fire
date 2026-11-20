"""Atmospheric and cloud masking for hyperspectral data."""

import numpy as np
from typing import Dict


class AtmosphericMask:
    """
    Create masks for atmospheric correction and cloud filtering.
    
    Implements standard masking approaches for:
        - Cloud detection
        - Cloud shadow detection
        - Water masking
        - Snow/ice detection
    """
    
    def __init__(self):
        """Initialize atmospheric masker."""
        pass
    
    def detect_clouds_swir(
        self,
        swir1: np.ndarray,
        threshold: float = 0.15
    ) -> np.ndarray:
        """
        Detect clouds using SWIR1 reflectance threshold.
        
        Clouds typically have high reflectance in SWIR.
        
        Args:
            swir1: SWIR1 band (~1650 nm)
            threshold: Reflectance above this is cloudy
            
        Returns:
            Boolean cloud mask
        """
        return swir1 > threshold
    
    def detect_shadows_ndsi(
        self,
        nir: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.15
    ) -> np.ndarray:
        """
        Detect cloud shadows.
        
        Shadows are dark in both NIR and SWIR.
        Uses ratio: nir/swir1 < threshold
        
        Args:
            nir: NIR band (~860 nm)
            swir1: SWIR1 band (~1650 nm)
            threshold: Ratio below this indicates shadow
            
        Returns:
            Boolean shadow mask
        """
        return (nir / (swir1 + 1e-10)) < threshold
    
    def detect_water_ndwi(
        self,
        nir: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.0
    ) -> np.ndarray:
        """
        Detect water using NDWI.
        
        Water has positive NDWI values.
        
        Args:
            nir: NIR band
            swir1: SWIR1 band
            threshold: NDWI above this is water
            
        Returns:
            Boolean water mask
        """
        ndwi = (nir - swir1) / (nir + swir1 + 1e-10)
        return ndwi > threshold
    
    def detect_snow_ndsi(
        self,
        green: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.4
    ) -> np.ndarray:
        """
        Detect snow using NDSI.
        
        Snow has high green reflectance and low SWIR.
        
        Args:
            green: Green band
            swir1: SWIR1 band
            threshold: NDSI threshold
            
        Returns:
            Boolean snow mask
        """
        ndsi = (green - swir1) / (green + swir1 + 1e-10)
        return ndsi > threshold
    
    def create_clear_mask(
        self,
        bands: Dict[str, np.ndarray],
        max_cloud: float = 0.2
    ) -> Dict[str, np.ndarray]:
        """
        Create comprehensive clear-sky mask.
        
        Args:
            bands: Dictionary with 'nir', 'swir1', 'green' keys
            max_cloud: Maximum allowed cloud fraction
            
        Returns:
            Dictionary of individual and combined masks
        """
        nir = bands.get('nir')
        swir1 = bands.get('swir1')
        green = bands.get('green')
        
        masks = {}
        
        if swir1 is not None:
            masks['cloud'] = self.detect_clouds_swir(swir1)
        if nir is not None and swir1 is not None:
            masks['shadow'] = self.detect_shadows_ndsi(nir, swir1)
            masks['water'] = self.detect_water_ndwi(nir, swir1)
        if green is not None and swir1 is not None:
            masks['snow'] = self.detect_snow_ndsi(green, swir1)
        
        # Combined clear mask
        clear = np.ones(list(masks.values())[0].shape, dtype=bool)
        for mask in masks.values():
            clear &= ~mask
        masks['clear'] = clear
        
        return masks


def apply_acorn_correction(
    radiance: np.ndarray,
    solar_zenith: float,
    wavelengths: np.ndarray
) -> np.ndarray:
    """
    Apply ACORN atmospheric correction.
    
    Placeholder for actual atmospheric correction.
    Production code would call ACORN or Py6S.
    
    Args:
        radiance: At-sensor radiance
        solar_zenith: Solar zenith angle (degrees)
        wavelengths: Sensor wavelengths (nm)
        
    Returns:
        Corrected surface reflectance
    """
    # Simplified correction (production would use proper model)
    cos_sz = np.cos(np.radians(solar_zenith))
    reflectance = radiance / (cos_sz + 1e-10)
    return np.clip(reflectance, 0, 1)
