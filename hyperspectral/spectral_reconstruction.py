"""Spectral reconstruction from sparse or degraded data.

Implements methods for recovering full spectra from partial measurements,
useful for handling missing bands or interpolation.
"""

import numpy as np
from typing import Optional


class SpectralReconstruction:
    """
    Reconstruct full spectra from partial or degraded observations.
    
    Methods include:
        - Linear interpolation
        - Spectral smoothing
        - Gap filling
    """
    
    def fill_spectral_gaps(
        self,
        spectrum: np.ndarray,
        mask: np.ndarray,
        method: str = 'linear'
    ) -> np.ndarray:
        """
        Fill gaps in spectrum using interpolation.
        
        Args:
            spectrum: Input spectrum with gaps (NaN where missing)
            mask: Boolean mask of valid values
            method: Interpolation method
            
        Returns:
            Gap-filled spectrum
        """
        filled = spectrum.copy()
        valid_indices = np.where(mask)[0]
        
        if len(valid_indices) < 2:
            return filled
        
        if method == 'linear':
            # Linear interpolation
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
        """
        Apply spectral smoothing using moving average.
        
        Args:
            spectrum: Input spectrum
            window_size: Smoothing window size
            
        Returns:
            Smoothed spectrum
        """
        kernel = np.ones(window_size) / window_size
        from scipy.ndimage import convolve1d
        return convolve1d(spectrum, kernel, mode='nearest')
    
    def reconstruct_from_subset(
        self,
        subset_spectrum: np.ndarray,
        subset_indices: np.ndarray,
        full_length: int
    ) -> np.ndarray:
        """
        Reconstruct full spectrum from subset of bands.
        
        Args:
            subset_spectrum: Available bands
            subset_indices: Indices of available bands
            full_length: Target spectrum length
            
        Returns:
            Reconstructed full spectrum
        """
        full = np.full(full_length, np.nan)
        full[subset_indices] = subset_spectrum
        
        # Interpolate gaps
        mask = ~np.isnan(full)
        return self.fill_spectral_gaps(full, mask)


def reconstruct_temporal_gaps(
    temporal_series: np.ndarray,
    gap_indices: np.ndarray,
    method: str = 'linear'
) -> np.ndarray:
    """
    Reconstruct temporal gaps in spectral time series.
    
    Args:
        temporal_series: [time, bands] array with gaps
        gap_indices: Time indices with gaps
        method: Interpolation method
        
    Returns:
        Gap-filled temporal series
    """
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
