"""
Hyperspectral processing module for wildfire prediction.

Processors for multiple hyperspectral sensors:
    - AVIRIS: Airborne, 224-425 bands
    - EMIT: ISS, 285 bands
    - PRISMA: Satellite, 239 bands
    - HLS: Harmonized Landsat-Sentinel

Spectral analysis tools:
    - Indices: NDVI, NBR, MSI, NDMI, SAVI
    - PCA: Dimensionality reduction
    - Quality: SNR, noise estimation
    - Reconstruction: Gap filling, interpolation
"""

from .aviris_processor import AVIRISProcessor, process_aviris_directory
from .emit_processor import EMITProcessor, batch_process_emit
from .prisma_processor import PrismaProcessor, batch_process_prisma
from .hls_processor import HLSProcessor, process_hls_file
from .spectral_indices import SpectralIndices, detect_burns, classify_severity
from .spectral_extraction import (
    extract_pixel_spectrum,
    extract_window_spectrum,
    extract_point_samples
)
from .spectral_pca import SpectralPCA, apply_pca_to_cube
from .spectral_quality import SpectralQuality
from .atmospheric_mask import AtmosphericMask, apply_acorn_correction
from .spectral_alignment import SpectralAligner, align_different_sensors
from .spectral_reconstruction import SpectralReconstruction
from .reconstruction_evaluation import (
    spectral_angle_mapper,
    reconstruction_metrics,
    evaluate_band_wise
)

__all__ = [
    'AVIRISProcessor',
    'EMITProcessor',
    'PrismaProcessor',
    'HLSProcessor',
    'SpectralIndices',
    'SpectralPCA',
    'SpectralQuality',
    'AtmosphericMask',
    'SpectralAligner',
    'SpectralReconstruction',
]
