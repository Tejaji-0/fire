
import numpy as np
from typing import Optional
class SpectralReconstruction:
    def fill_spectral_gaps(
        self,
        spectrum: np.ndarray,
        mask: np.ndarray,
        method: str = 'linear'
    ) -> np.ndarray:
        filled = spectrum.copy()
        valid_indices = np.where(mask)[0]
        if len(valid_indices) < 2:
            return filled
        if method == 'linear':
            gaps = np.where(~mask)[0]
            filled[gaps] = np.interp(
                gaps,
                valid_indices,
                spectrum[mask]
            )
        elif method == 'spline' and len(valid_indices) > 3:
            from scipy.interpolate import CubicSpline
            cs = CubicSpline(valid_indices, spectrum[mask])
            filled[~mask] = cs(np.where(~mask)[0])
        return filled
    def smooth_spectrum(
        self,
        spectrum: np.ndarray,
        window_size: int = 5
    ) -> np.ndarray:
        kernel = np.ones(window_size) / window_size
        from scipy.ndimage import convolve1d
        return convolve1d(spectrum, kernel, mode='nearest')
    def reconstruct_from_subset(
        self,
        subset_spectrum: np.ndarray,
        subset_indices: np.ndarray,
        full_length: int
    ) -> np.ndarray:
        full = np.full(full_length, np.nan)
        full[subset_indices] = subset_spectrum
        mask = ~np.isnan(full)
        return self.fill_spectral_gaps(full, mask)
def reconstruct_temporal_gaps(
    temporal_series: np.ndarray,
    gap_indices: np.ndarray,
    method: str = 'linear'
) -> np.ndarray:
    filled = temporal_series.copy()
    n_time, n_bands = temporal_series.shape
    for band in range(n_bands):
        valid = ~np.isnan(temporal_series[:, band])
        if valid.sum() > 1:
            filled[gap_indices, band] = np.interp(
                gap_indices,
                np.where(valid)[0],
                temporal_series[valid, band]
            )
    return filled