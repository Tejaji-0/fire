"""Quality assessment for hyperspectral data."""

import numpy as np
from typing import Dict, Tuple


class SpectralQuality:
    """
    Assess quality of hyperspectral data cubes.
    
    Computes metrics for:
        - Noise estimation
        - Spectral consistency
        - Spatial coverage
    """
    
    def estimate_noise(
        self,
        cube: np.ndarray,
        method: str = 'diff'
    ) -> np.ndarray:
        """
        Estimate noise level per band.
        
        Methods:
            - 'diff': Difference between adjacent bands
            - 'spatial': Spatial homogeneity in uniform regions
            
        Args:
            cube: Input data cube
            method: Noise estimation method
            
        Returns:
            Noise estimate per band
        """
        if method == 'diff':
            # Use difference between adjacent bands
            diff = np.diff(cube, axis=2)
            noise = np.nanstd(diff, axis=(0, 1)) / np.sqrt(2)
        else:
            # Use spatial variance
            noise = np.nanstd(cube, axis=(0, 1))
            
        return noise
    
    def signal_to_noise_ratio(
        self,
        cube: np.ndarray,
        noise: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """
        Calculate signal-to-noise ratio per band.
        
        SNR = mean(signal) / std(noise)
        
        Args:
            cube: Input data cube
            noise: Pre-calculated noise (if None, will estimate)
            
        Returns:
            SNR per band
        """
        if noise is None:
            noise = self.estimate_noise(cube)
        
        signal = np.nanmean(cube, axis=(0, 1))
        snr = signal / (noise + 1e-10)
        
        return snr
    
    def detect_spectral_outliers(
        self,
        cube: np.ndarray,
        threshold: float = 3.0
    ) -> np.ndarray:
        """
        Detect spectral outliers using Z-score.
        
        Args:
            cube: Input cube
            threshold: Z-score threshold
            
        Returns:
            Boolean mask of outlier pixels
        """
        # Calculate mean spectrum
        mean_spec = np.nanmean(cube, axis=(0, 1))
        
        # Calculate spectral differences
        diff = cube - mean_spec
        
        # Z-score across all bands
        zscore = np.nanmean(np.abs(diff), axis=2) / (
            np.nanstd(np.nanmean(np.abs(diff), axis=2)) + 1e-10
        )
        
        return zscore > threshold
    
    def calculate_band_correlation(
        self,
        cube: np.ndarray
    ) -> np.ndarray:
        """
        Calculate correlation matrix between bands.
        
        Args:
            cube: Input cube
            
        Returns:
            Correlation matrix [n_bands, n_bands]
        """
        rows, cols, bands = cube.shape
        X = cube.reshape(-1, bands)
        
        # Remove NaN
        valid = ~np.isnan(X).any(axis=1)
        X_clean = X[valid]
        
        # Correlation matrix
        corr = np.corrcoef(X_clean.T)
        
        return corr
    
    def assess_quality(
        self,
        cube: np.ndarray
    ) -> Dict[str, float]:
        """
        Comprehensive quality assessment.
        
        Args:
            cube: Input cube
            
        Returns:
            Dictionary of quality metrics
        """
        noise = self.estimate_noise(cube)
        snr = self.signal_to_noise_ratio(cube, noise)
        outliers = self.detect_spectral_outliers(cube)
        
        return {
            'mean_noise': float(np.nanmean(noise)),
            'mean_snr_db': float(10 * np.log10(np.nanmean(snr) + 1e-10)),
            'outlier_fraction': float(np.nanmean(outliers)),
            'nan_fraction': float(np.isnan(cube).mean()),
            'min_band_corr': float(np.min(self.calculate_band_correlation(cube)))
        }
