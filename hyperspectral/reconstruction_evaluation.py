"""Evaluation metrics for spectral reconstruction quality."""

import numpy as np
from typing import Dict, Optional


def spectral_angle_mapper(
    observed: np.ndarray,
    reference: np.ndarray
) -> float:
    """
    Calculate Spectral Angle Mapper (SAM) similarity.
    
    SAM measures angle between spectra in n-dimensional space.
    Range: 0 (identical) to π/2 (orthogonal).
    
    Args:
        observed: Observed spectrum
        reference: Reference spectrum
        
    Returns:
        SAM angle in radians
    """
    num = np.dot(observed, reference)
    den = np.linalg.norm(observed) * np.linalg.norm(reference)
    if den == 0:
        return np.pi / 2
    angle = np.arccos(np.clip(num / den, -1, 1))
    return angle


def spectral_information_divergence(
    observed: np.ndarray,
    reference: np.ndarray
) -> float:
    """
    Calculate Spectral Information Divergence.
    
    Based on Kullback-Leibler divergence.
    
    Args:
        observed: Observed spectrum (probabilities)
        reference: Reference spectrum (probabilities)
        
    Returns:
        SID value
    """
    # Normalize to probabilities
    observed = observed / (observed.sum() + 1e-10)
    reference = reference / (reference.sum() + 1e-10)
    
    # Calculate SID
    sid = np.sum(
        observed * np.log((observed + 1e-10) / (reference + 1e-10)) +
        reference * np.log((reference + 1e-10) / (observed + 1e-10))
    )
    
    return sid


def reconstruction_metrics(
    reconstructed: np.ndarray,
    ground_truth: np.ndarray,
    mask: Optional[np.ndarray] = None
) -> Dict[str, float]:
    """
    Calculate comprehensive reconstruction quality metrics.
    
    Args:
        reconstructed: Reconstructed spectra
        ground_truth: Reference spectra
        mask: Optional mask of valid pixels
        
    Returns:
        Dictionary of metrics
    """
    if mask is not None:
        reconstructed = reconstructed[mask]
        ground_truth = ground_truth[mask]
    
    # RMSE
    rmse = np.sqrt(np.mean((reconstructed - ground_truth) ** 2))
    
    # MAE
    mae = np.mean(np.abs(reconstructed - ground_truth))
    
    # R-squared
    ss_res = np.sum((ground_truth - reconstructed) ** 2)
    ss_tot = np.sum((ground_truth - np.mean(ground_truth)) ** 2)
    r2 = 1 - ss_res / (ss_tot + 1e-10)
    
    # Mean SAM
    sam_values = [
        spectral_angle_mapper(reconstructed[i], ground_truth[i])
        for i in range(len(reconstructed))
    ]
    mean_sam = np.mean(sam_values)
    
    return {
        'rmse': float(rmse),
        'mae': float(mae),
        'r2': float(r2),
        'mean_sam': float(mean_sam),
        'max_abs_error': float(np.max(np.abs(reconstructed - ground_truth)))
    }


def evaluate_band_wise(
    reconstructed: np.ndarray,
    ground_truth: np.ndarray
) -> np.ndarray:
    """
    Calculate per-band RMSE.
    
    Args:
        reconstructed: [n_samples, n_bands]
        ground_truth: [n_samples, n_bands]
        
    Returns:
        RMSE per band
    """
    return np.sqrt(np.mean((reconstructed - ground_truth) ** 2, axis=0))
