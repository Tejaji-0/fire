"""Terrain features."""

import numpy as np


class TerrainFeatures:
    """Calculate terrain-based features."""
    
    def solar_radiation(self, slope, aspect, lat, day_of_year):
        """Calculate solar radiation."""
        gamma = 2 * np.pi * (day_of_year - 1) / 365
        delta = 0.409 * np.sin(gamma - 1.39)
        return np.clip(np.sin(slope) * np.cos(aspect), 0, 1)
    
    def fire_spread_potential(self, slope, wind_speed):
        """Fire spread potential."""
        return slope * 0.1 + wind_speed * 0.01
    
    def elevation_zone(self, elevation):
        """Categorize elevation zone."""
        zones = np.digitize(elevation, [0, 500, 1000, 1500, 2000, 3000])
        return zones
    
    def aspect_cardinal(self, aspect_degrees):
        """Convert aspect to cardinal direction."""
        directions = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
        idx = int((aspect_degrees + 22.5) / 45) % 8
        return directions[idx]
