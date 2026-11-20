"""Spectral extraction from hyperspectral data cubes."""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple, Optional, List


def extract_pixel_spectrum(
    cube: np.ndarray,
    row: int,
    col: int
) -> np.ndarray:
    """
    Extract spectrum at single pixel location.
    
    Args:
        cube: Hyperspectral cube [rows, cols, bands]
        row: Row index
        col: Column index
        
    Returns:
        1D spectrum array
    """
    return cube[row, col, :].copy()


def extract_window_spectrum(
    cube: np.ndarray,
    center_row: int,
    center_col: int,
    window_size: int = 3
) -> np.ndarray:
    """
    Extract average spectrum from spatial window.
    
    Args:
        cube: Hyperspectral cube
        center_row: Center row
        center_col: Center column
        window_size: Window size (must be odd)
        
    Returns:
        Mean spectrum over window
    """
    half = window_size // 2
    r_start = max(0, center_row - half)
    r_end = min(cube.shape[0], center_row + half + 1)
    c_start = max(0, center_col - half)
    c_end = min(cube.shape[1], center_col + half + 1)
    
    window = cube[r_start:r_end, c_start:c_end, :]
    return np.mean(window, axis=(0, 1))


def extract_point_samples(
    cube: np.ndarray,
    points: List[Tuple[int, int]],
    window_size: int = 1
) -> pd.DataFrame:
    """
    Extract spectra from multiple points.
    
    Args:
        cube: Hyperspectral cube
        points: List of (row, col) coordinates
        window_size: Window size for averaging
        
    Returns:
        DataFrame with spectra (rows=points, cols=bands)
    """
    spectra = []
    for i, (row, col) in enumerate(points):
        if window_size == 1:
            spec = extract_pixel_spectrum(cube, row, col)
        else:
            spec = extract_window_spectrum(cube, row, col, window_size)
        
        spectra.append({'point_id': i, 'row': row, 'col': col, **{
            f'band_{j}': spec[j] for j in range(len(spec))
        }})
    
    return pd.DataFrame(spectra)


def extract_polygon_mask(
    cube: np.ndarray,
    mask: np.ndarray
) -> np.ndarray:
    """
    Extract mean spectrum from masked region.
    
    Args:
        cube: Hyperspectral cube
        mask: Boolean 2D mask
        
    Returns:
        Mean spectrum over masked region
    """
    return np.mean(cube[mask], axis=0)


def extract_temporal_series(
    cubes: List[np.ndarray],
    points: List[Tuple[int, int]]
) -> pd.DataFrame:
    """
    Extract temporal spectral series from multiple dates.
    
    Args:
        cubes: List of data cubes (one per date)
        points: List of (row, col) coordinates
        
    Returns:
        DataFrame with columns [date, point_id, band_0, band_1, ...]
    """
    records = []
    for date_idx, cube in enumerate(cubes):
        for pt_idx, (row, col) in enumerate(points):
            spectrum = extract_pixel_spectrum(cube, row, col)
            record = {
                'date_idx': date_idx,
                'point_id': pt_idx,
                **{f'band_{i}': spectrum[i] for i in range(len(spectrum))}
            }
            records.append(record)
    
    return pd.DataFrame(records)


def save_spectral_library(
    spectra: pd.DataFrame,
    output_path: Path,
    wavelengths: Optional[np.ndarray] = None
):
    """
    Save extracted spectra to spectral library format.
    
    Supports CSV and NPZ formats.
    """
    output_path = Path(output_path)
    
    if output_path.suffix == '.csv':
        spectra.to_csv(output_path, index=False)
    elif output_path.suffix == '.npz':
        np.savez(output_path, spectra=spectra.values, columns=spectra.columns)
    else:
        raise ValueError(f"Unsupported format: {output_path.suffix}")
