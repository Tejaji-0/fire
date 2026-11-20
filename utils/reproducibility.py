"""Reproducibility utilities."""

import numpy as np
import random
from typing import Optional


def set_seed(seed: int = 42):
    """Set random seeds for reproducibility."""
    np.random.seed(seed)
    random.seed(seed)
    
    try:
        import torch
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


class SeedManager:
    """Manage random seeds across runs."""
    
    def __init__(self, base_seed: int = 42):
        """Initialize seed manager."""
        self.base_seed = base_seed
        self.current_seed = base_seed
    
    def set_seed(self, seed: Optional[int] = None):
        """Set seed."""
        if seed is None:
            seed = self.current_seed
        
        set_seed(seed)
        self.current_seed = seed
    
    def next_seed(self) -> int:
        """Get next seed."""
        self.current_seed += 1
        return self.current_seed
