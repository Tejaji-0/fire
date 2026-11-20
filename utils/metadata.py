from datetime import datetime
from typing import Dict
import json
class MetadataTracker:
    def __init__(self):
        self.metadata = {}
    def add(self, key: str, value):
        self.metadata[key] = value
    def add_timestamp(self):
        self.metadata['created_at'] = datetime.now().isoformat()
    def to_dict(self) -> Dict:
        return self.metadata
    def save(self, path: str):
        with open(path, 'w') as f:
            json.dump(self.metadata, f, indent=2)
    def load(self, path: str):
        with open(path) as f:
            self.metadata = json.load(f)