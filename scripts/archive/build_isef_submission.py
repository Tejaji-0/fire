"""Build a minimal, independently verifiable ISEF submission directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "submission/isef"
MARKER = ".generated_isef_submission"

FILES = {
    "docs/ISEF_SUBMISSION_README.md": "README.md",
    "paper/isef_latex/main.tex": "paper/main.tex",
    "paper/isef_latex/README.md": "paper/README.md",
    "paper/isef_latex/ABSTRACT.txt": "paper/ABSTRACT.txt",
    "paper/isef_latex/generated_stats.json": "paper/generated_stats.json",
    "paper/isef_latex/build_single/main.pdf": "paper/ISEF_PAPER.pdf",
    "docs/ISEF_FORMS_CHECKLIST.md": "forms/FORMS_CHECKLIST.md",
    "docs/ISEF_DATA_PROVENANCE.md": "environment/DATA_PROVENANCE.md",
    "docs/AI_ASSISTANCE_DISCLOSURE.md": "environment/AI_ASSISTANCE_DISCLOSURE.md",
    "ENVIRONMENT.md": "environment/ENVIRONMENT.md",
    "requirements.txt": "environment/requirements.txt",
    "CITATION.cff": "environment/CITATION.cff",
    "BUFFERED_CONTROL_SENSITIVITY_V1.md": "reports/BUFFERED_CONTROL_SENSITIVITY_V1.md",
    "ONSET_IDENTIFIABILITY_AUDIT_V1.md": "reports/ONSET_IDENTIFIABILITY_AUDIT_V1.md",
    "REPRODUCIBILITY_AUDIT_V3.md": "reports/REPRODUCIBILITY_AUDIT_V3.md",
    "DATASET_V2_PARTIAL_AUDIT.md": "reports/DATASET_V2_PARTIAL_AUDIT.md",
    "FINAL_RESULTS_V2.md": "reports/FINAL_RESULTS_V2.md",
    "FINAL_METRICS_V2.json": "reports/FINAL_METRICS_V2.json",
    "FINAL_METRICS_V2.csv": "reports/FINAL_METRICS_V2.csv",
    "BOTTLENECKS.md": "reports/BOTTLENECKS.md",
    "CLEANUP_INVENTORY.md": "reports/CLEANUP_INVENTORY.md",
    "CLEANUP_REPORT.md": "reports/CLEANUP_REPORT.md",
    "GIT_STATUS_REPORT.md": "reports/GIT_STATUS_REPORT.md",
    "LOCAL_HISTORY_MODEL_V1.md": "reports/LOCAL_HISTORY_MODEL_V1.md",
    "LOCAL_WEATHER_AUGMENTATION_V1.md": "reports/LOCAL_WEATHER_AUGMENTATION_V1.md",
    "LOCAL_WEATHER_ACQUISITION_LOG.md": "reports/LOCAL_WEATHER_ACQUISITION_LOG.md",
    "LOCAL_TERRAIN_AUGMENTATION_V1.md": "reports/LOCAL_TERRAIN_AUGMENTATION_V1.md",
    "FPA_FOD_PILOT_V1.md": "reports/FPA_FOD_PILOT_V1.md",
    "LOCAL_ROAD_AUGMENTATION_V1.md": "reports/LOCAL_ROAD_AUGMENTATION_V1.md",
    "LOCAL_IGNITION_CLIMATOLOGY_V1.md": "reports/LOCAL_IGNITION_CLIMATOLOGY_V1.md",
    "LOCAL_HUMAN_TIMING_AUGMENTATION_V1.md": "reports/LOCAL_HUMAN_TIMING_AUGMENTATION_V1.md",
    "LOCAL_ISD_THUNDER_AUGMENTATION_V1.md": "reports/LOCAL_ISD_THUNDER_AUGMENTATION_V1.md",
    "OOF_LINEAGE_RECONCILIATION_V2.md": "reports/OOF_LINEAGE_RECONCILIATION_V2.md",
    "TRUE_EVENT_LIGHTNING_BLOCKER_V1.md": "reports/TRUE_EVENT_LIGHTNING_BLOCKER_V1.md",
    "NLDN_EVENT_DATA_REQUIREMENTS.md": "reports/NLDN_EVENT_DATA_REQUIREMENTS.md",
    "config/buffered_control_sensitivity_v1.json": "code/config/buffered_control_sensitivity_v1.json",
    "config/onset_identifiability_sensitivity_v1.json": "code/config/onset_identifiability_sensitivity_v1.json",
    "scripts/run_buffered_control_sensitivity_v1.py": "code/scripts/run_buffered_control_sensitivity_v1.py",
    "scripts/audit_buffered_control_sensitivity_v1.py": "code/scripts/audit_buffered_control_sensitivity_v1.py",
    "scripts/run_onset_identifiability_sensitivity_v1.py": "code/scripts/run_onset_identifiability_sensitivity_v1.py",
    "scripts/audit_onset_identifiability_sensitivity_v1.py": "code/scripts/audit_onset_identifiability_sensitivity_v1.py",
    "scripts/run_final_optimization_v2.py": "code/scripts/run_final_optimization_v2.py",
    "train_event_first_onset.py": "code/train_event_first_onset.py",
    "data/pipeline/label_emit_onset.py": "code/data_pipeline/label_emit_onset.py",
    "data/pipeline/match_onsets_to_emit.py": "code/data_pipeline/match_onsets_to_emit.py",
    "data/pipeline/extract_emit_onset.py": "code/data_pipeline/extract_emit_onset.py",
    "data/pipeline/build_event_first_controls.py": "code/data_pipeline/build_event_first_controls.py",
    "models/onset_classifier.py": "code/models/onset_classifier.py",
    "tests/test_buffered_control_sensitivity_v1.py": "tests/test_buffered_control_sensitivity_v1.py",
    "tests/test_onset_identifiability_sensitivity_v1.py": "tests/test_onset_identifiability_sensitivity_v1.py",
    "tests/test_isef_submission_package.py": "tests/test_isef_submission_package.py",
    "scripts/build_isef_submission.py": "code/scripts/build_isef_submission.py",
    "scripts/verify_isef_submission.py": "verify_submission.py",
    "config/90_90_evidence_v1.json": "code/config/90_90_evidence_v1.json",
    "scripts/build_90_90_evidence.py": "code/scripts/build_90_90_evidence.py",
    "tests/test_90_90_evidence.py": "tests/test_90_90_evidence.py",
    "config/local_wfigs_history_v1.json": "code/config/local_wfigs_history_v1.json",
    "config/local_history_model_v1.json": "code/config/local_history_model_v1.json",
    "scripts/download_local_wfigs_history.py": "code/scripts/download_local_wfigs_history.py",
    "scripts/build_local_history_cohort.py": "code/scripts/build_local_history_cohort.py",
    "scripts/train_local_history_model.py": "code/scripts/train_local_history_model.py",
    "scripts/audit_local_history_model.py": "code/scripts/audit_local_history_model.py",
    "tests/test_local_history_model.py": "tests/test_local_history_model.py",
    "data/raw/local_history_v1/source_manifest.json": "environment/local_history_source_manifest.json",
    "data/processed/local_history_v1/manifest.json": "data/processed/local_history_v1/manifest.json",
    "artifacts/local_history_model_v1/evaluation.json": "artifacts/local_history_model_v1/evaluation.json",
    "artifacts/local_history_model_v1/selection_frozen_before_2023.json": "artifacts/local_history_model_v1/selection_frozen_before_2023.json",
    "artifacts/local_history_model_v1/model_comparison.csv": "artifacts/local_history_model_v1/model_comparison.csv",
    "artifacts/local_history_model_v1/confusion_matrices.csv": "artifacts/local_history_model_v1/confusion_matrices.csv",
    "artifacts/local_history_model_v1/selected_temporal_oof_predictions.csv.gz": "artifacts/local_history_model_v1/selected_temporal_oof_predictions.csv.gz",
    "artifacts/local_history_model_v1/selected_outer_2023_predictions.csv.gz": "artifacts/local_history_model_v1/selected_outer_2023_predictions.csv.gz",
    "artifacts/local_history_model_v1/logistic_c01.joblib": "artifacts/local_history_model_v1/logistic_c01.joblib",
    "artifacts/local_history_model_v1/selected_sigmoid_calibrator.joblib": "artifacts/local_history_model_v1/selected_sigmoid_calibrator.joblib",
    "artifacts/local_history_model_v1/reproduction_audit.json": "artifacts/local_history_model_v1/reproduction_audit.json",
    "config/local_weather_power_v1.json": "code/config/local_weather_power_v1.json",
    "config/local_weather_power_augmentation_v1.json": "code/config/local_weather_power_augmentation_v1.json",
    "scripts/download_local_weather_power.py": "code/scripts/download_local_weather_power.py",
    "scripts/run_local_weather_augmentation.py": "code/scripts/run_local_weather_augmentation.py",
    "scripts/audit_local_weather_augmentation.py": "code/scripts/audit_local_weather_augmentation.py",
    "tests/test_local_weather_augmentation.py": "tests/test_local_weather_augmentation.py",
    "data/processed/local_weather_power_v1/weather_manifest.json": "environment/local_weather_power_manifest.json",
    "artifacts/local_weather_power_augmentation_v1/evaluation.json": "artifacts/local_weather_power_augmentation_v1/evaluation.json",
    "artifacts/local_weather_power_augmentation_v1/selection_frozen_for_future_acceptance.json": "artifacts/local_weather_power_augmentation_v1/selection_frozen_for_future_acceptance.json",
    "artifacts/local_weather_power_augmentation_v1/selected_rolling_oof_predictions.csv.gz": "artifacts/local_weather_power_augmentation_v1/selected_rolling_oof_predictions.csv.gz",
    "artifacts/local_weather_power_augmentation_v1/selected_model_for_future_acceptance.joblib": "artifacts/local_weather_power_augmentation_v1/selected_model_for_future_acceptance.joblib",
    "artifacts/local_weather_power_augmentation_v1/reproduction_audit.json": "artifacts/local_weather_power_augmentation_v1/reproduction_audit.json",
    "config/local_terrain_v1.json": "code/config/local_terrain_v1.json",
    "config/local_terrain_augmentation_v1.json": "code/config/local_terrain_augmentation_v1.json",
    "scripts/download_local_terrain.py": "code/scripts/download_local_terrain.py",
    "scripts/build_local_terrain_features.py": "code/scripts/build_local_terrain_features.py",
    "scripts/run_local_terrain_augmentation.py": "code/scripts/run_local_terrain_augmentation.py",
    "tests/test_local_terrain_augmentation.py": "tests/test_local_terrain_augmentation.py",
    "data/processed/local_terrain_v1/terrain_manifest.json": "environment/local_terrain_manifest.json",
    "artifacts/local_terrain_augmentation_v1/evaluation.json": "artifacts/local_terrain_augmentation_v1/evaluation.json",
    "artifacts/local_terrain_augmentation_v1/selection_frozen_for_future_acceptance.json": "artifacts/local_terrain_augmentation_v1/selection_frozen_for_future_acceptance.json",
    "artifacts/local_terrain_augmentation_v1/selected_model_for_future_acceptance.joblib": "artifacts/local_terrain_augmentation_v1/selected_model_for_future_acceptance.joblib",
    "config/isd_thunder_augmentation_v1.json": "code/config/isd_thunder_augmentation_v1.json",
    "scripts/run_isd_thunder_augmentation.py": "code/scripts/run_isd_thunder_augmentation.py",
    "tests/test_isd_thunder_augmentation.py": "tests/test_isd_thunder_augmentation.py",
    "artifacts/isd_thunder_augmentation_v1/evaluation.json": "artifacts/isd_thunder_augmentation_v1/evaluation.json",
    "artifacts/isd_thunder_augmentation_v1/selection_frozen_for_future_acceptance.json": "artifacts/isd_thunder_augmentation_v1/selection_frozen_for_future_acceptance.json",
    "artifacts/isd_thunder_augmentation_v1/selected_rolling_oof_predictions.csv.gz": "artifacts/isd_thunder_augmentation_v1/selected_rolling_oof_predictions.csv.gz",
    "artifacts/90_90_evidence_v1/evaluation.json": "artifacts/90_90_evidence_v1/evaluation.json",
    "artifacts/90_90_evidence_v1/experiment_config.json": "artifacts/90_90_evidence_v1/experiment_config.json",
    "artifacts/90_90_evidence_v1/threshold_feasibility.csv": "artifacts/90_90_evidence_v1/threshold_feasibility.csv",
    "artifacts/90_90_evidence_v1/selected_outer_predictions.csv": "artifacts/90_90_evidence_v1/selected_outer_predictions.csv",
    "artifacts/90_90_evidence_v1/selected_rolling_oof_predictions.csv": "artifacts/90_90_evidence_v1/selected_rolling_oof_predictions.csv",
    "artifacts/90_90_evidence_v1/frozen_confusion_matrix.csv": "artifacts/90_90_evidence_v1/frozen_confusion_matrix.csv",
    "artifacts/90_90_evidence_v1/precision_recall_feasibility.png": "artifacts/90_90_evidence_v1/precision_recall_feasibility.png",
}

DIRECTORIES = {
    "paper/isef_latex/sections": "paper/sections",
    "paper/isef_latex/figures": "paper/figures",
    "artifacts/buffered_control_sensitivity_v1": "artifacts/buffered_control_sensitivity_v1",
    "artifacts/onset_identifiability_sensitivity_v1": "artifacts/onset_identifiability_sensitivity_v1",
    "artifacts/reproducibility_audit_v3": "artifacts/reproducibility_audit_v3",
    "reports/90_90": "reports/90_90",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_output(*arguments: str) -> str:
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def prepare_destination(destination: Path, force: bool) -> None:
    if destination.exists():
        marker = destination / MARKER
        if not force or not marker.exists():
            raise ValueError(f"Refusing to replace non-generated directory: {destination}")
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    (destination / MARKER).write_text("Generated by scripts/build_isef_submission.py\n", encoding="utf-8")


def copy_file(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=DESTINATION)
    parser.add_argument("--force", action="store_true")
    arguments = parser.parse_args()
    destination = arguments.destination.resolve()
    if not destination.is_relative_to(ROOT.resolve()):
        raise ValueError("Submission destination must remain inside the repository")
    prepare_destination(destination, arguments.force)
    for source, relative in FILES.items():
        copy_file(ROOT / source, destination / relative)
    for source, relative in DIRECTORIES.items():
        source_root = ROOT / source
        for path in sorted(source_root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                copy_file(path, destination / relative / path.relative_to(source_root))

    status_lines = git_output("status", "--porcelain=v1").splitlines()
    metadata = {
        "package": "minimal_isef_submission",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": git_output("rev-parse", "HEAD"),
        "source_branch": git_output("branch", "--show-current"),
        "source_worktree_dirty": bool(status_lines),
        "source_status_counts": {
            "total": len(status_lines),
            "staged": sum(line[0] not in {" ", "?"} for line in status_lines),
            "modified": sum(line[1] not in {" ", "?"} for line in status_lines),
            "untracked": sum(line[:2] == "??" for line in status_lines),
        },
        "scientific_status": {
            "joint_90_90_demonstrated": False,
            "operationally_ready": False,
            "acceptance_evaluated": False,
            "selected_chronological_model": "full_thunder_hgb",
            "selected_threshold": 0.0012534582342333,
            "selected_precision": 0.005999473019261821,
            "selected_recall": 0.9024390243902439,
            "selected_average_precision": 0.018962710385963283,
            "selected_confusion": {"tn": 202946, "fp": 147125, "fn": 96, "tp": 888},
            "cohort": "natural-prevalence western-US pooled rolling temporal OOF development",
            "prevalence": 0.0028029795900927205,
            "positive_rows": 984,
            "dependency_groups": 355,
        },
        "manual_submission_blockers": [
            "Unsigned official fair forms are not included.",
            "School, mentor, fair/category, and project-date placeholders require student completion.",
            "Affiliated-fair SRC must determine applicable forms and rules year.",
        ],
        "excluded": [
            "raw and prepared source-data caches",
            "Dataset V2 partial feature rows and sealed acceptance labels",
            "consumed South Africa holdout",
            "credentials and local Earth Engine state",
            "unrelated historical checkpoints and generated browser assets",
        ],
    }
    (destination / "submission_metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    files = sorted(path for path in destination.rglob("*") if path.is_file() and path.name != "manifest.json")
    manifest = {
        path.relative_to(destination).as_posix(): {"sha256": sha256(path), "bytes": path.stat().st_size}
        for path in files
    }
    payload = {
        "package": "minimal_isef_submission",
        "operationally_ready": False,
        "acceptance_evaluated": False,
        "files": manifest,
    }
    (destination / "manifest.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    total_bytes = sum(item["bytes"] for item in manifest.values())
    print(json.dumps({
        "destination": str(destination), "files": len(manifest), "bytes": total_bytes,
        "mib": total_bytes / 1024 / 1024, "operationally_ready": False,
        "acceptance_evaluated": False,
    }, indent=2))


if __name__ == "__main__":
    main()