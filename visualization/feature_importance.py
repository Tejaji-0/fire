"""Feature importance visualization."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_feature_importance(
    importance_dict: dict,
    top_n: int = 20,
    figsize: tuple = (10, 8)
):
    """Plot feature importance."""
    df = pd.DataFrame({
        'feature': list(importance_dict.keys()),
        'importance': list(importance_dict.values())
    })
    
    df = df.sort_values('importance', ascending=True).tail(top_n)
    
    plt.figure(figsize=figsize)
    plt.barh(df['feature'], df['importance'])
    plt.xlabel('Importance')
    plt.title(f'Top {top_n} Feature Importance')
    plt.tight_layout()
    
    return plt
