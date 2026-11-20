"""Run the frozen rolling temporal gridMET fire-danger ablation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd

from scripts.run_local_terrain_augmentation import assess, make_model


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_gridmet_augmentation_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main() -> None:
    config = json.loads(CONFIG.read_text())
    output = ROOT / config["artifact_root"]
    output.mkdir(parents=True, exist_ok=True)
    if (output / "evaluation.json").exists():
        raise ValueError("gridMET augmentation already exists")
    manifest = json.loads((ROOT / config["gridmet_manifest"]).read_text())
    if manifest["acceptance_2024_accessed"] or manifest["acceptance_2025_accessed"]:
        raise ValueError("Acceptance firewall failed")
    weather = json.loads((ROOT / config["weather_evaluation"]).read_text())
    base_features = weather["selection"]["candidate_reports"]["history_weather_hgb"]["features"]
    years = {}
    gridmet_features = None
    for year in range(2018, 2024):
        frame = pd.read_csv(
            ROOT / config["weather_cohort_root"] / f"cohort_weather_{year}.csv.gz",
            low_memory=False,
        )
        features = pd.read_csv(
            ROOT / config["gridmet_root"] / f"gridmet_features_{year}.csv.gz",
            low_memory=False,
        )
        if gridmet_features is None:
            gridmet_features = [column for column in features if column != "sample_id"]
        expected_rows = len(frame)
        frame = frame.merge(features, on="sample_id", how="left", validate="one_to_one", indicator=True)
        if len(frame) != expected_rows or not frame["_merge"].eq("both").all():
            raise ValueError(f"gridMET key merge failed for {year}")
        frame = frame.drop(columns="_merge")
        years[year] = frame

    candidates = [
        ("weather_hgb", False, "hgb"),
        ("weather_gridmet_hgb", True, "hgb"),
        ("weather_gridmet_logistic", True, "logistic"),
    ]
    reports = {}
    score_table = None
    for order, (name, use_gridmet, estimator) in enumerate(candidates):
        numeric = base_features + (gridmet_features if use_gridmet else [])
        parts = []
        for fold, definition in enumerate(config["rolling_oof"]):
            fit = pd.concat([years[value] for value in definition["fit_years"]], ignore_index=True)
            check = years[definition["check_year"]]
            model = make_model({"estimator": estimator}, numeric)
            model.fit(fit[numeric + ["state"]], fit.label)
            rows = check[["sample_id", "year", "spatial_block100km", "label"]].copy()
            rows["score"] = model.predict_proba(check[numeric + ["state"]])[:, 1]
            rows["fold"] = fold
            parts.append(rows)
            print(f"{name} fold {fold}: {len(fit):,}/{len(check):,}", flush=True)
        oof = pd.concat(parts, ignore_index=True)
        report = assess(oof.label, oof.score)
        report.update({"candidate_order": order, "features": numeric})
        reports[name] = report
        if score_table is None:
            score_table = oof.drop(columns="score").copy()
        score_table[f"score_{name}"] = oof.score.to_numpy()

    selected = max(
        reports,
        key=lambda name: (
            reports[name]["best_precision_at_recall_90"],
            reports[name]["average_precision"],
            -reports[name]["candidate_order"],
        ),
    )
    improvement = reports[selected]["average_precision"] / reports["weather_hgb"]["average_precision"] - 1
    all_fit = pd.concat(list(years.values()), ignore_index=True)
    estimator = next(value for name, _, value in candidates if name == selected)
    numeric = reports[selected]["features"]
    model = make_model({"estimator": estimator}, numeric)
    model.fit(all_fit[numeric + ["state"]], all_fit.label)
    joblib.dump(model, output / "selected_model_for_future_acceptance.joblib")
    score_table["score"] = score_table[f"score_{selected}"]
    score_table["threshold"] = reports[selected]["threshold"]
    score_table["predicted"] = score_table.score >= score_table.threshold
    score_table.to_csv(output / "selected_rolling_oof_predictions.csv.gz", index=False, compression="gzip")
    selection = {
        "selected_candidate": selected,
        "candidate_reports": reports,
        "relative_ap_improvement": improvement,
        "material_improvement": improvement >= config["minimum_relative_ap_improvement"],
        "interim_70_70": reports[selected]["joint_70"],
        "primary_90_90": reports[selected]["joint_90"],
        "frozen_for_future_acceptance": True,
        "acceptance_evaluated": False,
    }
    write_json(output / "selection_frozen_for_future_acceptance.json", selection)
    evaluation = {
        "status": "complete_development_gridmet_augmentation",
        "selection": selection,
        "rows": len(all_fit),
        "positives": int(all_fit.label.sum()),
        "gridmet_manifest_sha256": sha256(ROOT / config["gridmet_manifest"]),
        "outer_evaluation_performed": False,
        "acceptance_2024_evaluated": False,
        "acceptance_2025_evaluated": False,
        "south_africa_reused": False,
        "earth_engine_used": False,
        "operationally_ready": False,
    }
    write_json(output / "evaluation.json", evaluation)
    (output / "experiment_config.json").write_bytes(CONFIG.read_bytes())
    files = [path for path in output.iterdir() if path.is_file() and path.name != "manifest.json"]
    write_json(output / "manifest.json", {"files": {path.name: sha256(path) for path in files}})
    print(json.dumps({"selected": selected, "reports": reports, "improvement": improvement}, indent=2))


if __name__ == "__main__":
    main()