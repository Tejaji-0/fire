import pandas as pd
import numpy as np
class HyperspectralFeatures:
    def __init__(self):
        pass
    def ndvi_trend(self, ndvi_series, window=7):
        return ndvi_series.rolling(window).mean()
    def ndvi_change_rate(self, ndvi_series, days=7):
        return np.gradient(ndvi_series) / days
    def vegetation_stress_index(self, red_edge, nir):
        return (nir - red_edge) / (nir + red_edge + 1e-10)
    def moisture_stress(self, swir1, nir):
        return swir1 / (nir + 1e-10)
    def burn_severity(self, nbr_pre, nbr_post):
        dnbr = nbr_pre - nbr_post
        severity = pd.cut(
            dnbr,
            bins=[-np.inf, -0.1, 0.1, 0.27, 0.66, np.inf],
            labels=['growth', 'unburned', 'low', 'moderate', 'high']
        )
        return severity