
import numpy as np
from scipy.interpolate import interp1d
from typing import Optional
class SpectralAligner:
    def __init__(self, target_wavelengths: np.ndarray):
        self.target_wavelengths = target_wavelengths
    def resample_spectrum(
        self,
        spectrum: np.ndarray,
        source_wavelengths: np.ndarray,
        method: str = 'linear'
    ) -> np.ndarray:
        kind = 'cubic' if method == 'cubic' and len(spectrum) > 3 else 'linear'
        interpolator = interp1d(
            source_wavelengths,
            spectrum,
            kind=kind,
            fill_value='extrapolate'
        )
        return interpolator(self.target_wavelengths)
    def resample_cube(
        self,
        cube: np.ndarray,
        source_wavelengths: np.ndarray
    ) -> np.ndarray:
        rows, cols, _ = cube.shape
        n_target = len(self.target_wavelengths)
        resampled = np.zeros((rows, cols, n_target))
        for i in range(rows):
            for j in range(cols):
                try:
                    resampled[i, j, :] = self.resample_spectrum(
                        cube[i, j, :],
                        source_wavelengths
                    )
                except:
                    resampled[i, j, :] = np.nan
        return resampled
def align_different_sensors(
    *sensor_data: tuple,
    common_wavelengths: Optional[np.ndarray] = None
) -> dict:
    if common_wavelengths is None:
        mins = [wl.min() for _, wl, _ in sensor_data]
        maxs = [wl.max() for _, wl, _ in sensor_data]
        common_min = max(mins)
        common_max = min(maxs)
        common_wavelengths = np.linspace(common_min, common_max, 200)
    aligner = SpectralAligner(common_wavelengths)
    results = {'wavelengths': common_wavelengths}
    for cube, wavelengths, name in sensor_data:
        resampled = aligner.resample_cube(cube, wavelengths)
        results[name] = resampled
    return results