
import numpy as np
from typing import Dict
class AtmosphericMask:
    def __init__(self):
        pass
    def detect_clouds_swir(
        self,
        swir1: np.ndarray,
        threshold: float = 0.15
    ) -> np.ndarray:
        return swir1 > threshold
    def detect_shadows_ndsi(
        self,
        nir: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.15
    ) -> np.ndarray:
        return (nir / (swir1 + 1e-10)) < threshold
    def detect_water_ndwi(
        self,
        nir: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.0
    ) -> np.ndarray:
        ndwi = (nir - swir1) / (nir + swir1 + 1e-10)
        return ndwi > threshold
    def detect_snow_ndsi(
        self,
        green: np.ndarray,
        swir1: np.ndarray,
        threshold: float = 0.4
    ) -> np.ndarray:
        ndsi = (green - swir1) / (green + swir1 + 1e-10)
        return ndsi > threshold
    def create_clear_mask(
        self,
        bands: Dict[str, np.ndarray],
        max_cloud: float = 0.2
    ) -> Dict[str, np.ndarray]:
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
    cos_sz = np.cos(np.radians(solar_zenith))
    reflectance = radiance / (cos_sz + 1e-10)
    return np.clip(reflectance, 0, 1)