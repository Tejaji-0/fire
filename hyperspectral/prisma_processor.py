"""PRISMA hyperspectral processor."""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict


class PrismaProcessor:
    """Process PRISMA 239-band hyperspectral data."""
    
    def __init__(self):
        self.wavelengths_vnir = np.linspace(400, 1010, 66)
        self.wavelengths_swir = np.linspace(920, 2500, 173)
    
    def load_file(self, filepath: Path) -> Dict:
        """Load PRISMA L2C HDF5 file."""
        import h5py
        with h5py.File(filepath, 'r') as f:
            return {
                'vnir': f['HDFEOS/SWATHS/PRS_L2C_HCO/Data Fields/VNIR_Cube'][()],
                'swir': f['HDFEOS/SWATHS/PRS_L2C_HCO/Data Fields/SWIR_Cube'][()],
                'wavelengths': f['/Wavelength'][()]
            }
    
    def compute_ndvi(self, data: Dict) -> np.ndarray:
        """Calculate NDVI from VNIR data."""
        vnir = data['vnir']
        r665_idx = 20
        r830_idx = 55
        return (vnir[..., r830_idx] - vnir[..., r665_idx]) / (
            vnir[..., r830_idx] + vnir[..., r665_idx] + 1e-10
        )


def batch_process_prisma(input_dir: Path, output_dir: Path) -> pd.DataFrame:
    """Batch process PRISMA files."""
    processor = PrismaProcessor()
    results = []
    for filepath in Path(input_dir).glob('*.h5'):
        try:
            data = processor.load_file(filepath)
            ndvi = processor.compute_ndvi(data)
            results.append({
                'file': filepath.name,
                'ndvi_mean': np.nanmean(ndvi),
                'status': 'success'
            })
        except Exception as e:
            results.append({
                'file': filepath.name,
                'status': 'failed',
                'error': str(e)
            })
    return pd.DataFrame(results)
