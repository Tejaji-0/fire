"""Benchmark Dataset V2 EE execution semantics on a small development-only batch."""

from __future__ import annotations

import json
import time
from pathlib import Path

import ee
import numpy as np
import pandas as pd

from scripts.build_dataset_v2 import _ee_feature_image, _ee_observation_image, load_config
from labels.build_matched_no_fire_controls import initialize_earth_engine

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "release/runtime_audit_dataset_v2/benchmark.json"


def features(rows: pd.DataFrame):
    return ee.FeatureCollection([ee.Feature(ee.Geometry.Point([row.longitude, row.latitude]),
        {"sample_id": row.sample_id}) for row in rows.itertuples()])


def execute_current(rows: pd.DataFrame, issue, config):
    collection = features(rows)
    observed = _ee_observation_image(ee, issue, config).reduceRegions(
        collection=collection, reducer=ee.Reducer.first(), scale=1000)
    return _ee_feature_image(ee, issue, config).reduceRegions(
        collection=observed, reducer=ee.Reducer.first(), scale=1000).getInfo()["features"]


def execute_combined(rows: pd.DataFrame, issue, config):
    image = _ee_observation_image(ee, issue, config).addBands(_ee_feature_image(ee, issue, config))
    return image.reduceRegions(collection=features(rows), reducer=ee.Reducer.first(), scale=1000).getInfo()["features"]


def normalize(payload):
    result = {}
    for feature in payload:
        properties = feature["properties"]
        identifier = properties["sample_id"]
        result[identifier] = {key: value for key, value in properties.items() if key != "sample_id"}
    return result


def compare(left: dict, right: dict) -> dict:
    if set(left) != set(right):
        raise ValueError("Benchmark implementations returned different sample IDs.")
    mismatches, compared = [], 0
    for identifier in sorted(left):
        if set(left[identifier]) != set(right[identifier]):
            mismatches.append({"sample_id": identifier, "reason": "property_set"})
            continue
        for key in left[identifier]:
            a, b = left[identifier][key], right[identifier][key]
            if a is None or b is None:
                equal = a is None and b is None
            elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
                equal = bool(np.isclose(a, b, rtol=1e-10, atol=1e-12, equal_nan=True))
            else:
                equal = a == b
            compared += 1
            if not equal and len(mismatches) < 20:
                mismatches.append({"sample_id": identifier, "feature": key, "current": a, "combined": b})
    return {"rows": len(left), "properties_compared": compared,
            "mismatch_count": len(mismatches), "mismatch_examples": mismatches,
            "semantics_equal": not mismatches}


def timed(callable_):
    started = time.perf_counter(); payload = callable_(); return payload, time.perf_counter()-started


def main() -> None:
    config = load_config()
    rows = pd.read_csv(ROOT / "data/processed/dataset_v2/frozen/samples/2018.csv")
    rows = rows.loc[rows.issue_date.eq("2018-05-01")].sort_values("sample_id").head(32)
    if len(rows) != 32:
        raise ValueError("Expected 32 frozen development rows for benchmark.")
    initialize_earth_engine(config["earth_engine_project"])
    ee.data.setMaxRetries(0); ee.data.setDeadline(120000)
    issue = pd.Timestamp("2018-05-01").date()
    current, current_seconds = timed(lambda: execute_current(rows, issue, config))
    combined, combined_seconds = timed(lambda: execute_combined(rows, issue, config))
    combined_repeat, repeat_seconds = timed(lambda: execute_combined(rows, issue, config))
    equivalence = compare(normalize(current), normalize(combined))
    repeat_equivalence = compare(normalize(combined), normalize(combined_repeat))
    report = {"scope": "development_only_32_frozen_rows_no_labels",
        "current_seconds": current_seconds, "combined_seconds": combined_seconds,
        "combined_repeat_seconds": repeat_seconds,
        "measured_speedup_current_over_combined": current_seconds/combined_seconds if combined_seconds else None,
        "current_vs_combined": equivalence, "combined_repeat_determinism": repeat_equivalence,
        "deadline_ms": 120000, "retries": 0,
        "interpretation": "A speedup is actionable only when semantics_equal and repeat determinism are true; network/cache variance remains."}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
