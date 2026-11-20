
import numpy as np
from typing import Dict, Tuple
class SpectralQuality:
    def estimate_noise(
        self,
        cube: np.ndarray,
        method: str = 'diff'
    ) -> np.ndarray:
        if method == 'diff':
            diff = np.diff(cube, axis=2)
            noise = np.nanstd(diff, axis=(0, 1)) / np.sqrt(2)
        else:
            noise = np.nanstd(cube, axis=(0, 1))
        return noise
    def signal_to_noise_ratio(
        self,
        cube: np.ndarray,
        noise: Optional[np.ndarray] = None
    ) -> np.ndarray:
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
        mean_spec = np.nanmean(cube, axis=(0, 1))
        diff = cube - mean_spec
        zscore = np.nanmean(np.abs(diff), axis=2) / (
            np.nanstd(np.nanmean(np.abs(diff), axis=2)) + 1e-10
        )
        return zscore > threshold
    def calculate_band_correlation(
        self,
        cube: np.ndarray
    ) -> np.ndarray:
        rows, cols, bands = cube.shape
        X = cube.reshape(-1, bands)
        valid = ~np.isnan(X).any(axis=1)
        X_clean = X[valid]
        corr = np.corrcoef(X_clean.T)
        return corr
    def assess_quality(
        self,
        cube: np.ndarray
    ) -> Dict[str, float]:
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