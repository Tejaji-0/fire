"""Calendar/temporal features."""

import pandas as pd
import numpy as np


class CalendarFeatures:
    """Create calendar-based features."""
    
    def season_features(self, month):
        """Season indicators."""
        seasons = {
            'winter': [12, 1, 2],
            'spring': [3, 4, 5],
            'summer': [6, 7, 8],
            'fall': [9, 10, 11]
        }
        
        result = {s: month in m for s, m in seasons.items()}
        return result
    
    def day_of_year_cyclical(self, day_of_year):
        """Cyclical day of year encoding."""
        sin_doy = np.sin(2 * np.pi * day_of_year / 365)
        cos_doy = np.cos(2 * np.pi * day_of_year / 365)
        return {'sin_doy': sin_doy, 'cos_doy': cos_doy}
    
    def is_weekend(self, day_of_week):
        """Weekend indicator."""
        return day_of_week >= 5
    
    def fire_season_indicator(self, month, region='west'):
        """Fire season indicator by region."""
        if region == 'west':
            return month in [6, 7, 8, 9, 10]
        elif region == 'southeast':
            return month in [3, 4, 5, 11, 12]
        return month in [6, 7, 8]
