"""Spectral visualization."""

import matplotlib.pyplot as plt
import numpy as np


def plot_spectral_signature(wavelengths, reflectance, ax=None):
    """Plot spectral signature."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(10, 6))
    
    ax.plot(wavelengths, reflectance)
    ax.set_xlabel('Wavelength (nm)')
    ax.set_ylabel('Reflectance')
    ax.set_title('Spectral Signature')
    ax.grid(True)
    
    return ax


def plot_spectral_cube_subset(cube, bands=[0, 10, 20], figsize=(15, 5)):
    """Plot subset of spectral cube."""
    fig, axes = plt.subplots(1, len(bands), figsize=figsize)
    
    for ax, band in zip(axes, bands):
        im = ax.imshow(cube[:, :, band], cmap='viridis')
        ax.set_title(f'Band {band}')
        plt.colorbar(im, ax=ax)
    
    return fig
