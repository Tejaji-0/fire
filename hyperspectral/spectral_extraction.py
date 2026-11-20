
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple, Optional, List
def extract_pixel_spectrum(
    cube: np.ndarray,
    row: int,
    col: int
) -> np.ndarray:
    return cube[row, col, :].copy()
def extract_window_spectrum(
    cube: np.ndarray,
    center_row: int,
    center_col: int,
    window_size: int = 3
) -> np.ndarray:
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
    return np.mean(cube[mask], axis=0)
def extract_temporal_series(
    cubes: List[np.ndarray],
    points: List[Tuple[int, int]]
) -> pd.DataFrame:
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
    output_path = Path(output_path)
    if output_path.suffix == '.csv':
        spectra.to_csv(output_path, index=False)
    elif output_path.suffix == '.npz':
        np.savez(output_path, spectra=spectra.values, columns=spectra.columns)
    else:
        raise ValueError(f"Unsupported format: {output_path.suffix}")