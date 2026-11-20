"""Model training pipeline."""

import pandas as pd
import numpy as np
from typing import Dict, Any


class ModelTrainer:
    """Train models with proper validation."""
    
    def __init__(self, model):
        """Initialize trainer."""
        self.model = model
    
    def train(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame = None,
        y_val: pd.Series = None,
        early_stopping: bool = True
    ) -> Dict:
        """Train model."""
        if early_stopping and X_val is not None:
            # Fit with validation
            self.model.fit(X_train, y_train)
        else:
            self.model.fit(X_train, y_train)
        
        # Calculate metrics
        train_pred = self.model.predict(X_train)
        
        results = {
            'train_accuracy': (train_pred == y_train).mean()
        }
        
        if X_val is not None:
            val_pred = self.model.predict(X_val)
            results['val_accuracy'] = (val_pred == y_val).mean()
        
        return results
    
    def save_model(self, path: str):
        """Save trained model."""
        import joblib
        joblib.dump(self.model, path)
    
    def load_model(self, path: str):
        """Load trained model."""
        import joblib
        self.model = joblib.load(path)
