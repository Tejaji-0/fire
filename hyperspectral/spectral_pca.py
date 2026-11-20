"""Principal Component Analysis for hyperspectral dimensionality reduction."""

import numpy as np
from typing import Tuple, Optional


class SpectralPCA:
    """
    PCA-based dimensionality reduction for hyperspectral data.
    
    Reduces high-dimensional spectral data to principal components
    while preserving variance for subsequent analysis.
    """
    
    def __init__(self, n_components: int = 10):
        """
        Initialize PCA transformer.
        
        Args:
            n_components: Number of principal components to retain
        """
        self.n_components = n_components
        self.mean_ = None
        self.components_ = None
        self.explained_variance_ = None
        self.explained_variance_ratio_ = None
    
    def fit(self, X: np.ndarray) -> 'SpectralPCA':
        """
        Fit PCA on spectral data.
        
        Args:
            X: Spectra array [n_samples, n_bands]
            
        Returns:
            self
        """
        # Center data
        self.mean_ = np.mean(X, axis=0)
        X_centered = X - self.mean_
        
        # Compute covariance
        n_samples = X.shape[0]
        cov = np.dot(X_centered.T, X_centered) / (n_samples - 1)
        
        # Eigen decomposition
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        
        # Sort by eigenvalue
        idx = np.argsort(eigenvalues)[::-1]
        eigenvalues = eigenvalues[idx]
        eigenvectors = eigenvectors[:, idx]
        
        # Store results
        self.components_ = eigenvectors[:, :self.n_components].T
        self.explained_variance_ = eigenvalues[:self.n_components]
        total_var = np.sum(eigenvalues)
        self.explained_variance_ratio_ = eigenvalues[:self.n_components] / total_var
        
        return self
    
    def transform(self, X: np.ndarray) -> np.ndarray:
        """
        Transform data to PCA space.
        
        Args:
            X: Spectra array [n_samples, n_bands]
            
        Returns:
            Transformed data [n_samples, n_components]
        """
        if self.mean_ is None:
            raise ValueError("PCA not fitted yet")
        X_centered = X - self.mean_
        return np.dot(X_centered, self.components_.T)
    
    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        """Fit and transform in one call."""
        return self.fit(X).transform(X)
    
    def inverse_transform(self, X_transformed: np.ndarray) -> np.ndarray:
        """
        Transform back to original space.
        
        Args:
            X_transformed: PCA-transformed data
            
        Returns:
            Reconstructed spectra
        """
        return np.dot(X_transformed, self.components_) + self.mean_


def apply_pca_to_cube(
    cube: np.ndarray,
    n_components: int = 10
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Apply PCA to hyperspectral cube.
    
    Args:
        cube: Input cube [rows, cols, bands]
        n_components: Number of components
        
    Returns:
        Tuple of (pca_cube, components, explained_variance_ratio)
        where pca_cube is [rows, cols, n_components]
    """
    # Flatten spatial dimensions
    rows, cols, n_bands = cube.shape
    X = cube.reshape(-1, n_bands)
    
    # Fit PCA
    pca = SpectralPCA(n_components=n_components)
    X_pca = pca.fit_transform(X)
    
    # Reshape back
    pca_cube = X_pca.reshape(rows, cols, n_components)
    
    return pca_cube, pca.components_, pca.explained_variance_ratio_
