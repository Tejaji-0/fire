"""Metadata utilities."""

from datetime import datetime
from typing import Dict
import json


class MetadataTracker:
    """Track metadata for runs."""
    
    def __init__(self):
        """Initialize tracker."""
        self.metadata = {}
    
    def add(self, key: str, value):
        """Add metadata entry."""
        self.metadata[key] = value
    
    def add_timestamp(self):
        """Add timestamp."""
        self.metadata['created_at'] = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        """Get metadata as dict."""
        return self.metadata
    
    def save(self, path: str):
        """Save metadata to JSON."""
        with open(path, 'w') as f:
            json.dump(self.metadata, f, indent=2)
    
    def load(self, path: str):
        """Load metadata from JSON."""
        with open(path) as f:
            self.metadata = json.load(f)
