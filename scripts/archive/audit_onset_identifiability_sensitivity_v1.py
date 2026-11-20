"""Audit the fail-closed onset-identifiability sensitivity without training."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/onset_identifiability_sensitivity_v1"
SOURCE = ROOT / "artifacts/buffered_control_sensitivity_v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    config = json.loads((OUTPUT / "experiment_config.json").read_text(encoding="utf-8"))
    evaluation = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
    eligibility = pd.read_csv(OUTPUT / "row_eligibility_audit.csv", low_memory=False)
    predictions = pd.read_csv(OUTPUT / "frozen_prediction_sensitivity.csv", low_memory=False)
    source_selection = json.loads((SOURCE / "selection_frozen_before_outer.json").read_text(encoding="utf-8"))
    frozen_threshold = float(source_selection["thresholds"]["buffered"]["combined_pca_logistic"])
    if not predictions.threshold.sub(frozen_threshold).abs().le(1e-15).all():
        raise ValueError("Frozen threshold changed")
    if not ((predictions.score >= predictions.threshold) == predictions.predicted).all():
        raise ValueError("Saved threshold decisions do not reproduce")
    if evaluation["status"] != "insufficient_support":
        raise ValueError("This audit is only for the preregistered fail-closed result")

    events = predictions.groupby("event_id").agg(
        rows=("sample_id", "size"), positives=("label", "sum"),
        eligible_rows=("row_strict_eligible", "sum"), retained=("strict_event_retained", "first"),
        split_group=("split_group", "first"),
    ).reset_index()
    if not events.rows.eq(3).all() or not events.positives.eq(1).all():
        raise ValueError("Frozen outer event triplets changed")
    positive = eligibility.loc[eligibility.label.eq(1)]
    controls = eligibility.loc[eligibility.label.eq(0)]
    flow = pd.DataFrame([
        {"stage": "frozen_outer_positive_events", "events": int(positive.event_id.nunique())},
        {"stage": "positive_lead_1_to_6", "events": int(positive.lead_valid.sum())},
        {"stage": "positive_90d_radius2_quiet", "events": int(positive.history_valid.sum())},
        {"stage": "positive_both_conditions", "events": int(positive.row_strict_eligible.sum())},
        {"stage": "complete_triplet_all_rows_eligible", "events": int(events.retained.sum())},
    ])
    flow.to_csv(OUTPUT / "support_flow.csv", index=False)
    withheld = {
        "precision_recall_curve": "withheld because preregistered minimum 20 positive events failed",
        "confusion_matrix": "withheld because preregistered minimum 20 positive events failed",
        "group_uncertainty": "withheld because the strict evaluation support gate failed",
        "threshold": frozen_threshold,
        "threshold_changed": False,
    }
    (OUTPUT / "withheld_performance_artifacts.json").write_text(json.dumps(withheld, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    forensic = {
        "status": "strict_onset_identifiability_not_evaluable_due_to_support",
        "target_definition_finding": {
            "current_target": "future nominal/high-confidence S-NPP type-0 vegetation-fire detection in a 5 km cell-day after 30-day radius-1 quiet history",
            "verified_new_wildfire_onset": False,
            "why": [
                "FIRMS type-0 is vegetation fire, not wildfire-only.",
                "The local index discards acquisition time and incident identity.",
                "Issue date is derived backward from the future cell-date and allows zero-day lead.",
                "No-detection history does not certify satellite observation opportunity.",
            ],
        },
        "support": {
            "outer_positive_events": int(positive.event_id.nunique()),
            "outer_control_rows": len(controls),
            "positive_zero_day_or_invalid_lead": int((~positive.lead_valid).sum()),
            "positive_prior_radius2_activity_90d": int((~positive.history_valid).sum()),
            "positive_failing_both": int((~positive.lead_valid & ~positive.history_valid).sum()),
            "positive_rows_passing_both": int(positive.row_strict_eligible.sum()),
            "control_rows_with_prior_radius2_activity_90d": int((~controls.history_valid).sum()),
            "complete_strict_event_triplets": int(events.retained.sum()),
            "strict_dependency_groups": int(predictions.loc[predictions.strict_event_retained, "split_group"].nunique()),
            "minimum_required_positive_events": int(config["support_gate"]["minimum_positive_events"]),
        },
        "hypothesis_result": {
            "outcome_label_identifiability_is_a_primary_bottleneck": True,
            "performance_effect_evaluable": False,
            "reason": "Only 15 complete strict triplets remain, below the preregistered 20-event gate.",
            "protocol_changed_after_result": False,
        },
        "feature_availability": {
            "emit": {"computational_window": "scene end before issue; age <=30 days", "operational_latency_verified": False},
            "era5": {"computational_window": "[issue-30d, issue)", "operational_latency_verified": False},
            "modis": {"computational_window": "acquisition-year minus two annual product", "operational_latency_verified": False},
            "post_onset_predictors_used": False,
        },
        "negative_interpretation": "Strict controls are detection-free under the tested index/window, not confirmed non-fire opportunities because observation availability is unknown.",
        "additional_evidence_needed": [
            "Incident-linked wildfire identifiers and discovery/ignition timestamps.",
            "Observation-opportunity history for every candidate negative and quiet-history day.",
            "Natural-prevalence, prospectively timestamped opportunities across multiple years.",
            "Adequate independent positive-event support after strict eligibility.",
        ],
        "models_trained": False,
        "threshold_changed": False,
        "operationally_ready": False,
        "acceptance_evaluated": False,
        "south_africa_reused": False,
        "dataset_v2_partial_rows_used": False,
    }
    (OUTPUT / "forensic_audit.json").write_text(json.dumps(forensic, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    hashes = {
        path.name: sha256_file(path) for path in sorted(OUTPUT.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    (OUTPUT / "manifest.json").write_text(json.dumps({
        "files": hashes, "models_trained": False, "threshold_changed": False,
        "operationally_ready": False, "acceptance_evaluated": False,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": forensic["status"],
        "complete_strict_event_triplets": forensic["support"]["complete_strict_event_triplets"],
        "minimum_required": forensic["support"]["minimum_required_positive_events"],
        "performance_effect_evaluable": forensic["hypothesis_result"]["performance_effect_evaluable"],
        "models_trained": False,
    }, indent=2))


if __name__ == "__main__":
    main()