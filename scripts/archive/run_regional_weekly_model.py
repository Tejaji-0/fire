"""Select, freeze, and evaluate once the 100 km block-week wildfire-activity model."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score

from scripts.run_local_terrain_augmentation import assess, make_model

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/regional_weekly_v1.json"
NON_FEATURES = {"spatial_block100km", "state", "issue_date", "year", "target_incidents"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def confusion(labels, predicted) -> dict:
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp), "precision": float(precision), "recall": float(recall), "f1": float(f1), "accuracy": float((tp + tn) / (tn + fp + fn + tp))}


def block_bootstrap(frame: pd.DataFrame, replicates: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    groups = {block: part for block, part in frame.groupby("spatial_block100km")}
    names = np.array(list(groups))
    values = {"precision": [], "recall": [], "f1": []}
    for _ in range(replicates):
        sample = pd.concat([groups[name] for name in rng.choice(names, size=len(names), replace=True)])
        result = confusion(sample.label, sample.predicted)
        for key in values:
            values[key].append(result[key])
    return {key: [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))] for key, v in values.items()}


def baseline_scores(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    return {
        "always_positive": np.ones(len(frame)),
        "persistence_last_7d": (frame.block_count_7d > 0).astype(float).to_numpy(),
        "prior_year_climatology": frame.prior_year_mean_same_window.to_numpy(dtype=float),
    }


def run_target(config: dict, cohort: pd.DataFrame, target: dict, numeric: list[str], output: Path) -> dict:
    label = f"label_{target['name']}"
    frame = cohort.assign(label=cohort[label])
    reports, oof_tables = {}, {}
    for order, candidate in enumerate(config["candidates"]):
        parts = []
        for fold, definition in enumerate(config["rolling_oof"]):
            fit = frame[frame.year.isin(definition["fit_years"])]
            check = frame[frame.year == definition["check_year"]]
            model = make_model(candidate, numeric)
            model.fit(fit[numeric + ["state"]], fit.label)
            rows = check[["spatial_block100km", "issue_date", "year", "label"]].copy()
            rows["score"] = model.predict_proba(check[numeric + ["state"]])[:, 1]
            rows["fold"] = fold
            parts.append(rows)
        oof = pd.concat(parts, ignore_index=True)
        report = assess(oof.label, oof.score)
        report["roc_auc"] = float(roc_auc_score(oof.label, oof.score))
        report["candidate_order"] = order
        reports[candidate["name"]] = report
        oof_tables[candidate["name"]] = oof
        print(f"[{target['name']}] {candidate['name']} OOF: AP {report['average_precision']:.4f} P@R90 {report['best_precision_at_recall_90']:.4f} joint90 {report['joint_90']}", flush=True)

    oof_check = frame[frame.year.isin([d["check_year"] for d in config["rolling_oof"]])]
    oof_baselines = {}
    for name, score in baseline_scores(oof_check).items():
        if name == "prior_year_climatology":
            oof_baselines[name] = {"average_precision": float(average_precision_score(oof_check.label, score)), **{k: v for k, v in assess(oof_check.label, score).items() if k in ("best_precision_at_recall_90", "selected_recall", "joint_90")}}
        else:
            oof_baselines[name] = confusion(oof_check.label, score >= 0.5)

    selected = max(reports, key=lambda name: (reports[name]["best_precision_at_recall_90"], reports[name]["average_precision"], -reports[name]["candidate_order"]))
    threshold = reports[selected]["threshold"]
    candidate = next(item for item in config["candidates"] if item["name"] == selected)
    selected_oof = oof_tables[selected].assign(threshold=threshold)
    selected_oof["predicted"] = (selected_oof.score >= threshold).astype(int)
    selected_oof.to_csv(output / f"{target['name']}_rolling_oof_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    write_json(output / f"{target['name']}_selection_frozen.json", {"selected_candidate": selected, "threshold": threshold, "candidate_reports": reports, "oof_baselines": oof_baselines, "features": numeric})

    # Threshold and model choice are frozen above; 2023 labels are read only below.
    fit = frame[frame.year.isin(config["outer"]["fit_years"])]
    outer = frame[frame.year == config["outer"]["evaluation_year"]]
    model = make_model(candidate, numeric)
    model.fit(fit[numeric + ["state"]], fit.label)
    joblib.dump(model, output / f"{target['name']}_model.joblib")
    scored = outer[["spatial_block100km", "issue_date", "year", "target_incidents", "label"]].copy()
    scored["score"] = model.predict_proba(outer[numeric + ["state"]])[:, 1]
    scored["threshold"] = threshold
    scored["predicted"] = (scored.score >= threshold).astype(int)
    scored.to_csv(output / f"{target['name']}_outer_2023_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    outer_result = confusion(scored.label, scored.predicted)
    outer_result.update({
        "average_precision": float(average_precision_score(scored.label, scored.score)),
        "roc_auc": float(roc_auc_score(scored.label, scored.score)),
        "prevalence": float(scored.label.mean()),
        "rows": int(len(scored)),
        "positives": int(scored.label.sum()),
        "bootstrap_95_block": block_bootstrap(scored, config["uncertainty"]["bootstrap_replicates"], config["uncertainty"]["seed"]),
        "joint_90_at_frozen_threshold": bool(outer_result["precision"] >= 0.9 and outer_result["recall"] >= 0.9),
    })
    outer_baselines = {}
    for name, score in baseline_scores(outer).items():
        if name == "prior_year_climatology":
            outer_baselines[name] = {"average_precision": float(average_precision_score(outer.label, score))}
        else:
            outer_baselines[name] = confusion(outer.label, score >= 0.5)
    importance = None
    if candidate["estimator"] == "logistic":
        names = model.named_steps["preprocess"].get_feature_names_out()
        coefficients = model.named_steps["model"].coef_[0]
        importance = dict(sorted(zip(names, map(float, coefficients)), key=lambda item: -abs(item[1]))[:15])
    print(f"[{target['name']}] 2023 frozen {selected}: P {outer_result['precision']:.4f} R {outer_result['recall']:.4f}", flush=True)
    return {"selected_candidate": selected, "threshold": threshold, "oof": reports[selected], "oof_baselines": oof_baselines, "outer_2023": outer_result, "outer_2023_baselines": outer_baselines, "top_logistic_coefficients": importance}


def main() -> None:
    config = json.loads(CONFIG.read_text())
    output = ROOT / config["artifact_root"]
    output.mkdir(parents=True, exist_ok=True)
    if (output / "evaluation.json").exists():
        raise ValueError("Regional weekly evaluation already exists; 2023 is evaluated once")
    cohort_path = ROOT / config["output_root"] / "cohort.csv.gz"
    cohort = pd.read_csv(cohort_path)
    numeric = [c for c in cohort.columns if c not in NON_FEATURES and not c.startswith("label_")]
    results = {target["name"]: run_target(config, cohort, target, numeric, output) for target in config["targets"].values()}
    evaluation = {
        "experiment_id": config["experiment_id"],
        "task": config["interpretation"],
        "cohort_sha256": sha256(cohort_path),
        "rows": int(len(cohort)),
        "blocks": int(cohort.spatial_block100km.nunique()),
        "results": results,
        "acceptance_2024_evaluated": False,
        "south_africa_reused": False,
    }
    write_json(output / "evaluation.json", evaluation)
    (output / "experiment_config.json").write_bytes(CONFIG.read_bytes())
    files = [path for path in output.iterdir() if path.is_file() and path.name != "manifest.json"]
    write_json(output / "manifest.json", {"files": {path.name: sha256(path) for path in sorted(files)}})


if __name__ == "__main__":
    main()
