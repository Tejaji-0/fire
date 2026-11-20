
import numpy as np
from typing import Tuple, Optional
class SpectralPCA:
    def __init__(self, n_components: int = 10):
        self.n_components = n_components
        self.mean_ = None
        self.components_ = None
        self.explained_variance_ = None
        self.explained_variance_ratio_ = None
    def fit(self, X: np.ndarray) -> 'SpectralPCA':
        self.mean_ = np.mean(X, axis=0)
        X_centered = X - self.mean_
        n_samples = X.shape[0]
        cov = np.dot(X_centered.T, X_centered) / (n_samples - 1)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        idx = np.argsort(eigenvalues)[::-1]
        eigenvalues = eigenvalues[idx]
        eigenvectors = eigenvectors[:, idx]
        self.components_ = eigenvectors[:, :self.n_components].T
        self.explained_variance_ = eigenvalues[:self.n_components]
        total_var = np.sum(eigenvalues)
        self.explained_variance_ratio_ = eigenvalues[:self.n_components] / total_var
        return self
    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.mean_ is None:
            raise ValueError("PCA not fitted yet")
        X_centered = X - self.mean_
        return np.dot(X_centered, self.components_.T)
    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)
    def inverse_transform(self, X_transformed: np.ndarray) -> np.ndarray:
        return np.dot(X_transformed, self.components_) + self.mean_
def apply_pca_to_cube(
    cube: np.ndarray,
    n_components: int = 10
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows, cols, n_bands = cube.shape
    X = cube.reshape(-1, n_bands)
    pca = SpectralPCA(n_components=n_components)
    X_pca = pca.fit_transform(X)
    pca_cube = X_pca.reshape(rows, cols, n_components)
    return pca_cube, pca.components_, pca.explained_variance_ratio_