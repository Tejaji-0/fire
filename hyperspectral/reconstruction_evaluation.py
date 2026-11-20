
import numpy as np
from typing import Dict, Optional
def spectral_angle_mapper(
    observed: np.ndarray,
    reference: np.ndarray
) -> float:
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
    observed = observed / (observed.sum() + 1e-10)
    reference = reference / (reference.sum() + 1e-10)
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
    if mask is not None:
        reconstructed = reconstructed[mask]
        ground_truth = ground_truth[mask]
    rmse = np.sqrt(np.mean((reconstructed - ground_truth) ** 2))
    mae = np.mean(np.abs(reconstructed - ground_truth))
    ss_res = np.sum((ground_truth - reconstructed) ** 2)
    ss_tot = np.sum((ground_truth - np.mean(ground_truth)) ** 2)
    r2 = 1 - ss_res / (ss_tot + 1e-10)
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
    return np.sqrt(np.mean((reconstructed - ground_truth) ** 2, axis=0))