from pathlib import Path
import json
from datetime import datetime
from typing import Dict, List
class ModelRegistry:
    def __init__(self, registry_path: str):
        self.registry_path = Path(registry_path)
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        if self.registry_path.exists():
            with open(self.registry_path) as f:
                self.registry = json.load(f)
        else:
            self.registry = {}
    def register_model(
        self,
        model_name: str,
        version: str,
        metrics: Dict,
        tags: List[str] = None
    ):
        if model_name not in self.registry:
            self.registry[model_name] = {}
        self.registry[model_name][version] = {
            'registered_at': datetime.now().isoformat(),
            'metrics': metrics,
            'tags': tags or []
        }
        self._save()
    def get_latest_version(self, model_name: str) -> str:
        versions = list(self.registry.get(model_name, {}).keys())
        return sorted(versions)[-1] if versions else None
    def _save(self):
        with open(self.registry_path, 'w') as f:
            json.dump(self.registry, f, indent=2)