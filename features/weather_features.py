"""Weather features."""
import pandas as pd

class WeatherFeatures:
    """Weather feature engineering."""
    
    def lagged_features(self, df, cols, lags=[1,7,30]):
        for col in cols:
            for lag in lags:
                df[f'{col}_lag{lag}'] = df[col].shift(lag)
        return df
