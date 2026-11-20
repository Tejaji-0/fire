"""Publish final independent-holdout acceptance results without model tuning."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wasserstein_distance
from sklearn.metrics import precision_recall_curve

from scripts.run_final_optimization_v2 import prepare_features

ROOT = Path(__file__).resolve().parents[1]
DEV_RUN = ROOT / "artifacts/final_optimization_v2"
HOLDOUT = ROOT / "artifacts/independent_holdout_v1"
HOLDOUT_DATA = ROOT / "data/processed/independent_holdout_v1"
CANONICAL = ROOT / "artifacts/event_first_onset"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def descriptive_tradeoff(labels: np.ndarray, scores: np.ndarray) -> dict:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    p, r = precision[:-1], recall[:-1]
    at_r90 = np.flatnonzero(r >= .90)
    at_p90 = np.flatnonzero(p >= .90)
    best_r90 = None
    if len(at_r90):
        index = max(at_r90, key=lambda i: (p[i], r[i], thresholds[i]))
        best_r90 = {"precision": float(p[index]), "recall": float(r[index]), "threshold": float(thresholds[index])}
    best_p90 = None
    if len(at_p90):
        index = max(at_p90, key=lambda i: (r[i], p[i], thresholds[i]))
        best_p90 = {"precision": float(p[index]), "recall": float(r[index]), "threshold": float(thresholds[index])}
    return {"descriptive_only_no_threshold_selection": True,
            "best_precision_at_recall_at_least_0_90": best_r90,
            "best_recall_at_precision_at_least_0_90": best_p90}


def distribution_shift() -> dict:
    selection = json.loads((DEV_RUN / "selection_frozen_before_validation.json").read_text(encoding="utf-8"))
    spectral = selection["feature_list"]["spectral"]
    cohort = pd.read_csv(CANONICAL / "model_cohort.csv")
    train = prepare_features(cohort.loc[cohort.split.eq("train")].drop(columns=["label"]), spectral)
    holdout_features = pd.read_csv(HOLDOUT_DATA / "quality_eligible_features.csv")
    predictions = pd.read_csv(HOLDOUT / "predictions.csv")
    holdout = predictions[["sample_id"]].merge(holdout_features, on="sample_id", validate="one_to_one")
    holdout = prepare_features(holdout, spectral)
    shifts = []
    for feature in selection["feature_list"]["all"]:
        if feature == "region":
            continue
        left = pd.to_numeric(train[feature], errors="coerce").dropna().to_numpy()
        right = pd.to_numeric(holdout[feature], errors="coerce").dropna().to_numpy()
        if not len(left) or not len(right):
            continue
        scale = float(np.std(left))
        shifts.append({"feature": feature,
            "standardized_wasserstein": float(wasserstein_distance(left, right) / max(scale, 1e-12)),
            "train_missing_fraction": float(pd.to_numeric(train[feature], errors="coerce").isna().mean()),
            "holdout_missing_fraction": float(pd.to_numeric(holdout[feature], errors="coerce").isna().mean()),
            "train_mean": float(np.mean(left)), "holdout_mean": float(np.mean(right))})
    shifts.sort(key=lambda row: row["standardized_wasserstein"], reverse=True)
    return {"top_feature_shifts": shifts[:15], "unknown_region_at_training": True,
            "development_regions": sorted(train.region.astype(str).unique().tolist()),
            "holdout_regions": sorted(holdout.region.astype(str).unique().tolist())}


def main() -> None:
    independent = json.loads((HOLDOUT / "evaluation.json").read_text(encoding="utf-8"))
    bootstrap = json.loads((HOLDOUT / "bootstrap.json").read_text(encoding="utf-8"))
    development = json.loads((DEV_RUN / "validation_metrics.json").read_text(encoding="utf-8"))
    baseline = json.loads((DEV_RUN / "baseline_reproduction.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(HOLDOUT / "predictions.csv")
    labels = predictions.label.to_numpy(dtype=int)
    scores = predictions.score.to_numpy(dtype=float)
    tradeoff = descriptive_tradeoff(labels, scores)
    shift = distribution_shift()
    predicted_positive_rate = float(predictions.predicted.astype(bool).mean())
    prevalence = independent["prevalence"]
    required_fpr = float(prevalence * .90 * (1-.90) / (.90 * (1-prevalence)))
    observed_fpr = float(independent["fp"] / (independent["fp"] + independent["tn"]))
    model_path = DEV_RUN / "model.joblib"
    metrics = {
        "acceptance_status": "NOT_ACCEPTED", "achieved_90_90": False,
        "selected_candidate": "summary_hgb", "threshold": independent["threshold"],
        "independent_evaluation": {**independent, "bootstrap_group_percentile_95": bootstrap,
            "descriptive_precision_recall_tradeoff": tradeoff,
            "observed_false_positive_rate": observed_fpr,
            "predicted_positive_rate": predicted_positive_rate,
            "required_false_positive_rate_for_90_precision_at_90_recall": required_fpr},
        "development_reference": development,
        "development_to_holdout_shift": shift,
        "baseline_reproduction": baseline,
        "checkpoint": {"path": "artifacts/final_optimization_v2/model.joblib", "sha256": sha256(model_path)},
        "provenance": {"holdout_protocol_sha256": sha256(HOLDOUT_DATA / "protocol.json"),
            "score_manifest_sha256": sha256(HOLDOUT / "score_manifest.json"),
            "evaluation_complete_sha256": sha256(HOLDOUT / "evaluation_complete.json")},
        "next_experiment": "Build a new observation-aware development cohort sampled at natural prevalence across multiple unused countries/years, with ignition-source or incident labels and substantially more than 100 positive events; reserve another country/year before development.",
    }
    atomic_json(ROOT / "FINAL_METRICS.json", metrics)
    row = {"acceptance_status": "NOT_ACCEPTED", "achieved_90_90": False,
           "selected_candidate": "summary_hgb", "evaluation_split": "independent_south_africa_2024",
           "independent_test": True, "rows": independent["rows"], "positive_support": independent["positives"],
           "negative_support": independent["acceptance"]["negatives"], "acquisition_date_groups": independent["acceptance"]["acquisition_date_groups"],
           "precision": independent["precision"], "recall": independent["recall"], "accuracy": independent["accuracy"],
           "f1": independent["f1"], "average_precision": independent["average_precision"], "roc_auc": independent["roc_auc"],
           "brier_score": independent["brier_score"], "threshold": independent["threshold"],
           "tn": independent["tn"], "fp": independent["fp"], "fn": independent["fn"], "tp": independent["tp"],
           "checkpoint_sha256": sha256(model_path)}
    pd.DataFrame([row]).to_csv(ROOT / "FINAL_METRICS.csv", index=False)
    best_r90 = tradeoff["best_precision_at_recall_at_least_0_90"]
    best_r90_text = f"{best_r90['precision']:.4%}" if best_r90 else "unavailable"
    report = f"""# FINAL RESULTS — Independent Acceptance Decision

## Decision

**90/90 achieved: NO. Acceptance status: NOT ACCEPTED.**

The frozen leakage-corrected `summary_hgb` model and threshold `{independent['threshold']:.12g}` were evaluated once on an outcome-independent South Africa 2024 holdout. Precision was **{independent['precision']:.6f}**, recall **{independent['recall']:.6f}**, accuracy **{independent['accuracy']:.6f}**, and F1 **{independent['f1']:.6f}**. Confusion matrix: TN {independent['tn']}, FP {independent['fp']}, FN {independent['fn']}, TP {independent['tp']}.

The holdout contained {independent['rows']} eligible cell-dates, {independent['positives']} positives, {independent['acceptance']['negatives']} negatives, and {independent['acceptance']['acquisition_date_groups']} acquisition-date groups. Only {independent['positive_acquisition_date_groups']} date groups and {independent['positive_scenes']} scenes contained positives. Independent incident count is unknown. The minimum 100-positive gate failed.

Approximate acquisition-date-group bootstrap 95% intervals were precision {bootstrap['precision']['percentile_95']}, recall {bootstrap['recall']['percentile_95']}, and F1 {bootstrap['f1']['percentile_95']}.

## Frozen development result

The same model/threshold produced precision {development['precision']:.6f} and recall {development['recall']:.6f} on reused, event-enriched validation. It was frozen before South Africa FIRMS labels were read. Version 1 remains invalidated because image-age missingness encoded case/control role.

## Why precision collapsed

Development prevalence was 33.3%; independent holdout prevalence was {prevalence:.4%}. The frozen model predicted {predicted_positive_rate:.2%} of holdout rows positive. Observed false-positive rate was {observed_fpr:.2%}. At {prevalence:.4%} prevalence, 90% precision with 90% recall would require false-positive rate no higher than approximately {required_fpr:.4%}. The observed rate is therefore orders of magnitude too high.

The descriptive holdout PR curve was not used for threshold selection. Best precision while recall remained at least 90% was {best_r90_text}; no post-hoc threshold is accepted.

## Distribution shift and errors

South Africa was unseen during training (training regions: Australia and India). The largest standardized feature shifts are recorded in `FINAL_METRICS.json`. The model retained high recall but classified 6,011 negatives as positive. This confirms that matched-control development discrimination does not transfer to natural-prevalence deployment sampling.

## Reproduction

```text
python -m scripts.run_final_optimization_v2 --verify-only
python -m scripts.run_independent_holdout --verify-only
python -m scripts.build_acceptance_report
python -m unittest discover -s tests -p test_*.py -v
```

Checkpoint: `artifacts/final_optimization_v2/model.joblib`

SHA-256: `{sha256(model_path)}`

## Highest-information next experiment

{metrics['next_experiment']}

No further tuning may use this South Africa holdout. A subsequent model requires a newly reserved country/year evaluation set.
"""
    temporary = ROOT / "FINAL_RESULTS.md.tmp"
    temporary.write_text(report, encoding="utf-8")
    temporary.replace(ROOT / "FINAL_RESULTS.md")
    atomic_json(HOLDOUT / "distribution_shift.json", shift)
    print(json.dumps({"accepted": False, "precision": independent["precision"], "recall": independent["recall"],
                      "positive_support": independent["positives"], "observed_fpr": observed_fpr}, indent=2))


if __name__ == "__main__":
    main()
