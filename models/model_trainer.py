import pandas as pd
import numpy as np
from typing import Dict, Any
class ModelTrainer:
    def __init__(self, model):
        self.model = model
    def train(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame = None,
        y_val: pd.Series = None,
        early_stopping: bool = True
    ) -> Dict:
        if early_stopping and X_val is not None:
            self.model.fit(X_train, y_train)
        else:
            self.model.fit(X_train, y_train)
        train_pred = self.model.predict(X_train)
        results = {
            'train_accuracy': (train_pred == y_train).mean()
        }
        if X_val is not None:
            val_pred = self.model.predict(X_val)
            results['val_accuracy'] = (val_pred == y_val).mean()
        return results
    def save_model(self, path: str):
        import joblib
        joblib.dump(self.model, path)
    def load_model(self, path: str):
        import joblib
        self.model = joblib.load(path)