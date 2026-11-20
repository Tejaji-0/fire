"""Benchmark bounded Dataset V2 resume on one completed 500-row batch."""

from __future__ import annotations

import json
import time
from pathlib import Path

import ee
import numpy as np
import pandas as pd

from labels.build_matched_no_fire_controls import initialize_earth_engine
from scripts.benchmark_dataset_v2_extraction import execute_current, normalize
from scripts.build_dataset_v2 import load_config

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "release/runtime_audit_dataset_v2/bounded_resume_benchmark.json"


def compare(reference: pd.DataFrame, observed: dict) -> dict:
    actual = pd.DataFrame([{"sample_id": key, **values} for key, values in observed.items()])
    if set(reference.sample_id) != set(actual.sample_id):
        raise ValueError("Benchmark row coverage differs from checkpoint.")
    reference = reference.set_index("sample_id").sort_index()
    actual = actual.set_index("sample_id").sort_index()
    common = sorted(set(reference.columns) & set(actual.columns))
    mismatches = []
    maximum_absolute_difference = 0.0
    compared = 0
    for column in common:
        left, right = reference[column], actual[column]
        for identifier, a, b in zip(reference.index, left, right):
            if pd.isna(a) or pd.isna(b):
                equal = pd.isna(a) and pd.isna(b)
            elif isinstance(a, (int, float, np.number)) and isinstance(b, (int, float, np.number)):
                difference = abs(float(a)-float(b)); maximum_absolute_difference = max(maximum_absolute_difference, difference)
                equal = bool(np.isclose(a, b, rtol=1e-10, atol=1e-12))
            else:
                equal = a == b
            compared += 1
            if not equal and len(mismatches) < 20:
                mismatches.append({"sample_id": identifier, "feature": column, "saved": None if pd.isna(a) else a, "benchmark": None if pd.isna(b) else b})
    return {"rows": len(reference), "columns_compared": len(common), "values_compared": compared,
        "mismatch_count": len(mismatches), "mismatch_examples": mismatches,
        "maximum_absolute_difference": maximum_absolute_difference,
        "semantics_equal": not mismatches,
        "missing_fraction_saved": float(reference[common].isna().mean().mean()),
        "missing_fraction_benchmark": float(actual[common].isna().mean().mean()),
        "observation_nulls": int(actual["observation_opportunity"].isna().sum())}


def main() -> None:
    config = load_config()
    samples = pd.read_csv(ROOT / "data/processed/dataset_v2/frozen/samples/2018.csv")
    rows = samples.loc[samples.issue_date.eq("2018-05-01")].iloc[:500]
    if len(rows) != 500:
        raise ValueError("Expected exact frozen 500-row benchmark batch.")
    reference = pd.read_csv(ROOT / "data/processed/dataset_v2/feature_batches/2018_20180501_000000.csv")
    initialize_earth_engine(config["earth_engine_project"])
    ee.data.setMaxRetries(0); ee.data.setDeadline(120000)
    attempts = 0; errors = []; payload = None
    started = time.perf_counter()
    for attempt in range(3):
        attempts += 1
        try:
            payload = execute_current(rows, pd.Timestamp("2018-05-01").date(), config)
            break
        except Exception as error:
            errors.append({"type": type(error).__name__, "message": str(error)})
            if attempt == 2:
                raise
    seconds = time.perf_counter()-started
    comparison = compare(reference, normalize(payload))
    report = {"scope": "one_completed_frozen_development_batch_no_labels",
        "rows": len(rows), "seconds": seconds, "rows_per_second": len(rows)/seconds,
        "attempts": attempts, "transient_failures": len(errors), "errors": errors,
        "deadline_ms": 120000, "maximum_retries": 2, "comparison": comparison,
        "actionable": bool(comparison["semantics_equal"] and comparison["observation_nulls"] == 0),
        "note": "This measures bounded recovery, not a change in feature expression or sampling."}
    OUTPUT.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
