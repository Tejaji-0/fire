"""Model loader."""

from pathlib import Path
import joblib


class ModelLoader:
    """Load and version models."""
    
    def __init__(self, model_dir: str):
        """Initialize loader."""
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
    
    def load(self, model_name: str):
        """Load model by name."""
        path = self.model_dir / f"{model_name}.pkl"
        return joblib.load(path)
    
    def save(self, model, model_name: str):
        """Save model."""
        path = self.model_dir / f"{model_name}.pkl"
        joblib.dump(model, path)
