"""PR curve plotting."""

import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve


def plot_pr_curve(y_true, y_scores, ax=None):
    """Plot precision-recall curve."""
    precision, recall, _ = precision_recall_curve(y_true, y_scores)
    
    if ax is None:
        fig, ax = plt.subplots(figsize=(8, 6))
    
    ax.plot(recall, precision, linewidth=2)
    ax.set_xlabel('Recall')
    ax.set_ylabel('Precision')
    ax.set_title('Precision-Recall Curve')
    ax.grid(True)
    
    return ax
