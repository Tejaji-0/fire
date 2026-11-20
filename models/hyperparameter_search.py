"""Hyperparameter search."""

from sklearn.model_selection import RandomizedSearchCV
from typing import Dict, Any


class HyperparameterSearch:
    """Randomized hyperparameter search."""
    
    def __init__(
        self,
        model,
        param_distributions: Dict[str, Any],
        n_iter: int = 10,
        cv: int = 3,
        scoring: str = 'roc_auc'
    ):
        """Initialize search."""
        self.search = RandomizedSearchCV(
            model,
            param_distributions,
            n_iter=n_iter,
            cv=cv,
            scoring=scoring,
            random_state=42,
            n_jobs=-1
        )
    
    def fit(self, X, y):
        """Run hyperparameter search."""
        self.search.fit(X, y)
        return self
    
    def get_best_params(self) -> Dict:
        """Get best parameters."""
        return self.search.best_params_
    
    def get_best_model(self):
        """Get best model."""
        return self.search.best_estimator_
