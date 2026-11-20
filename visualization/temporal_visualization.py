"""Temporal visualization."""

import matplotlib.pyplot as plt
import pandas as pd


def plot_time_series(
    df: pd.DataFrame,
    date_col: str,
    value_cols: list,
    figsize: tuple = (12, 6)
):
    """Plot time series."""
    plt.figure(figsize=figsize)
    
    for col in value_cols:
        plt.plot(df[date_col], df[col], label=col)
    
    plt.xlabel('Date')
    plt.ylabel('Value')
    plt.title('Time Series')
    plt.legend()
    plt.grid(True)
    
    return plt


def plot_seasonal_trend(
    df: pd.DataFrame,
    date_col: str,
    value_col: str
):
    """Plot seasonal trend."""
    df['month'] = df[date_col].dt.month
    monthly_avg = df.groupby('month')[value_col].mean()
    
    plt.figure(figsize=(10, 6))
    plt.plot(monthly_avg.index, monthly_avg.values, marker='o')
    plt.xlabel('Month')
    plt.ylabel(value_col)
    plt.title('Seasonal Trend')
    plt.grid(True)
    
    return plt
