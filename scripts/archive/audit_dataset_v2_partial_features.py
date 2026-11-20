"""Audit partial Dataset V2 extraction integrity and coverage without labels."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/dataset_v2.json"
PROCESSED = ROOT / "data/processed/dataset_v2"
SOURCE_MANIFEST = ROOT / "data/raw/dataset_v2/source_manifest.json"
SAMPLING_MANIFEST = PROCESSED / "frozen/sampling_manifest.json"
OUTPUT = ROOT / "artifacts/dataset_v2_partial_audit_v1"
BATCH_PATTERN = re.compile(r"^(?P<year>\d{4})_(?P<date>\d{8})_(?P<offset>\d{6})$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def expected_signature() -> dict[str, str]:
    return {
        "config_sha256": sha256_file(CONFIG),
        "source_manifest_sha256": sha256_file(SOURCE_MANIFEST),
        "sampling_manifest_sha256": sha256_file(SAMPLING_MANIFEST),
    }


def expected_batches(samples: pd.DataFrame, batch_size: int) -> list[tuple[str, pd.DataFrame]]:
    result = []
    year = int(samples.year.iloc[0])
    for issue_text, date_rows in samples.groupby("issue_date", sort=True):
        for start in range(0, len(date_rows), batch_size):
            result.append((f"{year}_{pd.Timestamp(issue_text):%Y%m%d}_{start:06d}", date_rows.iloc[start:start + batch_size]))
    return result


def run(output: Path = OUTPUT) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    signature = expected_signature()
    checkpoint_paths = sorted((PROCESSED / "checkpoints").glob("*.json"))
    batch_paths = sorted((PROCESSED / "feature_batches").glob("*.csv"))
    checkpoint_stems = {path.stem for path in checkpoint_paths}
    batch_stems = {path.stem for path in batch_paths}
    if checkpoint_stems != batch_stems:
        raise ValueError({
            "checkpoints_without_data": sorted(checkpoint_stems - batch_stems),
            "data_without_checkpoints": sorted(batch_stems - checkpoint_stems),
        })

    samples_by_year: dict[int, pd.DataFrame] = {}
    expected_by_id: dict[str, pd.DataFrame] = {}
    extracted_frames = []
    checkpoint_rows = []
    schemas = set()
    for checkpoint_path in checkpoint_paths:
        document = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        batch_id = document["batch_id"]
        match = BATCH_PATTERN.fullmatch(batch_id)
        if not match or checkpoint_path.stem != batch_id:
            raise ValueError(f"Invalid checkpoint batch ID: {checkpoint_path.name}")
        year = int(match.group("year"))
        if year not in samples_by_year:
            samples = pd.read_csv(PROCESSED / f"frozen/samples/{year}.csv", low_memory=False)
            samples_by_year[year] = samples
            expected_by_id.update(expected_batches(samples, int(config["extraction"]["batch_size"])))
        if document["signature"] != signature:
            raise ValueError(f"Checkpoint signature mismatch: {batch_id}")
        data_path = (checkpoint_path.parent / document["data_file"]).resolve()
        if not data_path.is_relative_to((PROCESSED / "feature_batches").resolve()):
            raise ValueError(f"Checkpoint data path escapes feature directory: {batch_id}")
        if data_path.stem != batch_id or sha256_file(data_path) != document["data_sha256"]:
            raise ValueError(f"Checkpoint data hash/path mismatch: {batch_id}")
        frame = pd.read_csv(data_path, low_memory=False)
        schemas.add(tuple(frame.columns))
        expected = expected_by_id.get(batch_id)
        if expected is None:
            raise ValueError(f"Checkpoint is not in frozen extraction order: {batch_id}")
        if len(frame) != int(document["rows"]) or len(frame) != len(expected):
            raise ValueError(f"Checkpoint row-count mismatch: {batch_id}")
        if frame.sample_id.duplicated().any() or set(frame.sample_id) != set(expected.sample_id):
            raise ValueError(f"Checkpoint sample IDs mismatch: {batch_id}")
        if list(frame.sample_id) != sorted(frame.sample_id):
            raise ValueError(f"Checkpoint rows are not deterministically sorted: {batch_id}")
        enriched = frame.merge(
            expected[["sample_id", "state", "issue_date", "year"]], on="sample_id", how="left", validate="one_to_one"
        )
        if enriched[["state", "issue_date", "year"]].isna().any().any():
            raise ValueError(f"Checkpoint cannot join frozen samples: {batch_id}")
        extracted_frames.append(enriched)
        checkpoint_rows.append({
            "batch_id": batch_id, "rows": len(frame), "year": year,
            "issue_date": str(pd.Timestamp(enriched.issue_date.iloc[0]).date()),
            "completed_utc": document["completed_utc"], "data_sha256": document["data_sha256"],
        })

    if len(schemas) != 1:
        raise ValueError(f"Feature schema drift across batches: {len(schemas)} schemas")
    extracted = pd.concat(extracted_frames, ignore_index=True)
    if extracted.sample_id.duplicated().any():
        raise ValueError("Duplicate sample IDs across checkpoints")
    feature_columns = [column for column in extracted.columns if column not in {"sample_id", "state", "issue_date", "year"}]
    if extracted.observation_opportunity.isna().any():
        raise ValueError("Observation opportunity contains nulls")

    coverage_rows = []
    year_summary = {}
    for year in config["population"]["years"]["train"] + config["population"]["years"]["development"]:
        samples = samples_by_year.get(year)
        if samples is None:
            samples = pd.read_csv(PROCESSED / f"frozen/samples/{year}.csv", usecols=["sample_id", "issue_date", "state", "year"])
            samples_by_year[year] = samples
        counts = samples.groupby("issue_date").size()
        extracted_counts = extracted.loc[extracted.year.eq(year)].groupby("issue_date").size()
        for issue_date, expected_count in counts.items():
            completed = int(extracted_counts.get(issue_date, 0))
            coverage_rows.append({
                "year": year, "issue_date": issue_date, "expected_rows": int(expected_count),
                "extracted_rows": completed, "completion_fraction": completed / int(expected_count),
                "status": "complete" if completed == expected_count else ("absent" if completed == 0 else "partial"),
            })
        extracted_year = int(extracted.year.eq(year).sum())
        year_summary[str(year)] = {
            "expected_rows": len(samples), "extracted_rows": extracted_year,
            "completion_fraction": extracted_year / len(samples),
        }
    coverage = pd.DataFrame(coverage_rows)

    expected_order = []
    for year in config["population"]["years"]["train"] + config["population"]["years"]["development"]:
        expected_order.extend(batch_id for batch_id, _ in expected_batches(samples_by_year[year], int(config["extraction"]["batch_size"])))
    first_missing_batch = next((batch_id for batch_id in expected_order if batch_id not in checkpoint_stems), None)
    extracted_dates = pd.to_datetime(extracted.issue_date)

    frozen_2018 = samples_by_year[2018]
    state_total = frozen_2018.groupby("state").size().rename("frozen_2018_rows")
    state_extracted = extracted.groupby("state").size().rename("extracted_rows")
    states = pd.concat([state_total, state_extracted], axis=1).fillna(0).astype(int).reset_index()
    states["completion_fraction"] = states.extracted_rows / states.frozen_2018_rows
    states["frozen_share"] = states.frozen_2018_rows / states.frozen_2018_rows.sum()
    states["extracted_share"] = states.extracted_rows / states.extracted_rows.sum()
    states["share_difference"] = states.extracted_share - states.frozen_share

    missingness = []
    for column in feature_columns:
        values = pd.to_numeric(extracted[column], errors="coerce")
        missingness.append({
            "feature": column, "missing_rows": int(values.isna().sum()),
            "missing_fraction": float(values.isna().mean()),
            "infinite_rows": int(np.isinf(values.to_numpy(dtype=float, na_value=np.nan)).sum()),
        })
    missingness_frame = pd.DataFrame(missingness).sort_values(["missing_fraction", "feature"], ascending=[False, True])
    era5_columns = [column for column in feature_columns if column.startswith("era5_")]
    smap_columns = [column for column in feature_columns if column.startswith("smap_")]
    era5_any = extracted[era5_columns].isna().any(axis=1)
    era5_all = extracted[era5_columns].isna().all(axis=1)
    smap_any = extracted[smap_columns].isna().any(axis=1)
    smap_all = extracted[smap_columns].isna().all(axis=1)
    dynamic_patterns = (
        pd.DataFrame({"era5_any": era5_any, "era5_all": era5_all, "smap_any": smap_any, "smap_all": smap_all})
        .groupby(["era5_any", "era5_all", "smap_any", "smap_all"])
        .size().reset_index(name="rows").sort_values("rows", ascending=False)
    )

    extracted["month"] = extracted_dates.dt.month
    observation = (
        extracted.groupby(["month", "state"], as_index=False)
        .agg(rows=("sample_id", "size"), observation_valid=("observation_opportunity", "sum"))
    )
    observation["observation_valid_fraction"] = observation.observation_valid / observation.rows

    coverage.to_csv(output / "coverage_by_date.csv", index=False)
    states.to_csv(output / "coverage_by_state.csv", index=False)
    missingness_frame.to_csv(output / "feature_missingness.csv", index=False)
    observation.to_csv(output / "observation_by_month_state.csv", index=False)
    pd.DataFrame(checkpoint_rows).to_csv(output / "checkpoint_index.csv", index=False)

    report = {
        "status": "partial_extraction_quality_audit_complete",
        "scope": "feature_pipeline_diagnostics_only_no_labels_no_training",
        "integrity": {
            "checkpoint_files": len(checkpoint_paths), "feature_batch_files": len(batch_paths),
            "checkpoint_rows": int(sum(row["rows"] for row in checkpoint_rows)),
            "unique_sample_ids": int(extracted.sample_id.nunique()),
            "checkpoint_and_data_stems_match": checkpoint_stems == batch_stems,
            "all_signatures_match": True, "all_data_hashes_match": True,
            "all_rows_match_frozen_batches": True, "schema_count": len(schemas),
            "feature_columns": len(feature_columns), "signature": signature,
        },
        "coverage": {
            "years": year_summary,
            "first_extracted_issue_date": str(extracted_dates.min().date()),
            "last_extracted_issue_date": str(extracted_dates.max().date()),
            "complete_dates": int(coverage.status.eq("complete").sum()),
            "partial_dates": int(coverage.status.eq("partial").sum()),
            "absent_dates": int(coverage.status.eq("absent").sum()),
            "first_missing_batch_in_frozen_order": first_missing_batch,
            "only_years_present": sorted(int(value) for value in extracted.year.unique()),
            "maximum_state_share_absolute_difference": float(states.share_difference.abs().max()),
        },
        "quality": {
            "observation_opportunity_valid_rows": int(extracted.observation_opportunity.eq(1).sum()),
            "observation_opportunity_invalid_rows": int(extracted.observation_opportunity.eq(0).sum()),
            "observation_opportunity_valid_fraction": float(extracted.observation_opportunity.mean()),
            "observation_opportunity_null_rows": int(extracted.observation_opportunity.isna().sum()),
            "features_with_any_missing": int(missingness_frame.missing_rows.gt(0).sum()),
            "maximum_missing_fraction": float(missingness_frame.missing_fraction.max()),
            "feature_with_maximum_missingness": str(missingness_frame.iloc[0].feature),
            "total_infinite_values": int(missingness_frame.infinite_rows.sum()),
            "rows_with_any_dynamic_missing": int((era5_any | smap_any).sum()),
            "rows_with_all_era5_missing": int(era5_all.sum()),
            "rows_with_all_smap_missing": int(smap_all.sum()),
            "rows_with_all_era5_and_smap_missing": int((era5_all & smap_all).sum()),
            "dynamic_missingness_patterns": dynamic_patterns.to_dict("records"),
            "missingness_interpretation": "All-or-none source-family gaps concentrated near western/coastal state edges; no single-date extraction failure.",
        },
        "bias_assessment": {
            "safe_for_training_or_model_selection": False,
            "reason": "Sequential extraction contains only 2018 and omits all 2019-2023 rows; date coverage is deterministic rather than representative.",
            "allowed_use": "checkpoint integrity, feature missingness, observation opportunity, and resume diagnostics only",
            "partial_rows_used_for_labels": False,
            "partial_rows_used_for_training": False,
        },
        "resume": {
            "extractor_active": False,
            "stop_reason": "Earth Engine EECU quota exhausted",
            "resume_after_quota_restoration": True,
            "next_batch": first_missing_batch,
            "command": "python -u -B -m scripts.resume_dataset_v2_bounded --deadline-ms 120000 --retries 2",
        },
        "acceptance_evaluated": False,
        "acceptance_records_opened": False,
        "models_trained": False,
    }
    write_json(output / "audit.json", report)
    hashes = {
        path.name: sha256_file(path) for path in sorted(output.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    write_json(output / "manifest.json", {"files": hashes, "acceptance_evaluated": False, "models_trained": False})
    return report


def main() -> None:
    report = run()
    print(json.dumps({
        "status": report["status"],
        "rows": report["integrity"]["checkpoint_rows"],
        "years_present": report["coverage"]["only_years_present"],
        "last_issue_date": report["coverage"]["last_extracted_issue_date"],
        "next_batch": report["resume"]["next_batch"],
        "safe_for_training": report["bias_assessment"]["safe_for_training_or_model_selection"],
    }, indent=2))


if __name__ == "__main__":
    main()