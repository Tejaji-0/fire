"""Execution-only adapter: initialize Earth Engine, then run frozen holdout v1."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from labels.build_matched_no_fire_controls import initialize_earth_engine
from scripts.run_independent_holdout import DEFAULT_CONFIG, REPO_ROOT, atomic_json, load_config, run


def main() -> None:
    config = load_config(DEFAULT_CONFIG)
    processed = REPO_ROOT / config["outputs"]["prepared"]
    protocol_path = processed / "protocol.json"
    if not protocol_path.exists():
        raise FileNotFoundError("Frozen protocol required before execution recovery.")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    before = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    initialize_earth_engine("pre-ignition-prediction")
    result = run(DEFAULT_CONFIG, resume=True)
    after = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    if before != after:
        raise ValueError("Execution adapter changed the frozen protocol.")
    provenance = {
        "scope": "execution_only_earth_engine_initialization",
        "scientific_protocol_sha256": before,
        "adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sampling_or_labels_changed": False,
        "result": result,
    }
    atomic_json(REPO_ROOT / config["outputs"]["artifacts"] / "execution_adapter.json", provenance)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
