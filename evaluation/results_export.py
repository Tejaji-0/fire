"""Results export."""

import pandas as pd
import json
from pathlib import Path
from typing import Dict


class ResultsExporter:
    """Export evaluation results."""
    
    def __init__(self, output_dir: str):
        """Initialize exporter."""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def export_metrics(self, metrics: Dict, filename: str):
        """Export metrics to JSON."""
        path = self.output_dir / f"{filename}.json"
        
        with open(path, 'w') as f:
            json.dump(metrics, f, indent=2)
        
        print(f"Exported to {path}")
    
    def export_predictions(
        self,
        y_true: pd.Series,
        y_pred: pd.Series,
        y_prob: pd.Series,
        filename: str
    ):
        """Export predictions to CSV."""
        path = self.output_dir / f"{filename}.csv"
        
        df = pd.DataFrame({
            'y_true': y_true,
            'y_pred': y_pred,
            'y_prob': y_prob
        })
        
        df.to_csv(path, index=False)
        print(f"Exported to {path}")
