
import numpy as np
from typing import Dict
class SpectralIndices:
    WAVELENGTHS = {
        'red': 665,      'nir': 860,
        'swir1': 1650,   'swir2': 2200,
        'green': 560,    'blue': 490
    }
    @staticmethod
    def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        return (nir - red) / (nir + red + 1e-10)
    @staticmethod
    def nbr(nir: np.ndarray, swir2: np.ndarray) -> np.ndarray:
        return (nir - swir2) / (nir + swir2 + 1e-10)
    @staticmethod
    def ndmi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
        return (nir - swir1) / (nir + swir1 + 1e-10)
    @staticmethod
    def msi(swir1: np.ndarray, nir: np.ndarray) -> np.ndarray:
        return swir1 / (nir + 1e-10)
    @staticmethod
    def savi(red: np.ndarray, nir: np.ndarray, L: float = 0.5) -> np.ndarray:
        return (1 + L) * (nir - red) / (nir + red + L + 1e-10)
    @staticmethod
    def evi2(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        return 2.5 * (nir - red) / (nir + 2.4 * red + 1 + 1e-10)
    @staticmethod
    def ndwi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
        return (nir - swir1) / (nir + swir1 + 1e-10)
    @classmethod
    def calculate_all(cls, bands: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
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
    return nbr < threshold
def classify_severity(nbr: np.ndarray) -> np.ndarray:
    severity = np.zeros_like(nbr, dtype=np.int8)
    severity[nbr < 0.1] = 1
    severity[nbr < -0.1] = 2
    severity[nbr < -0.25] = 3
    return severity