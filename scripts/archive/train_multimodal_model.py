"""Train and evaluate the multimodal wildfire-onset model on real features only.

Protocol (same as the repo's preregistered augmentation runs):
  * rolling temporal out-of-fold: fit 2018-19 -> score 2020, ..., fit 2018-22 -> score 2023
  * metrics pooled over the 2020-2023 OOF scores (351,055 cell-days)
  * spatial-block bootstrap (100 km blocks) for 95% CIs

Candidates add feature groups cumulatively (an ablation like the paper's) and
try three HGB settings. The candidate with the best pooled OOF AP is selected,
then refit on all 2018-2023 data for deployment.

Outputs (artifacts/multimodal_demo_v1/):
  evaluation.json, oof_predictions.csv.gz, model_final.joblib, model_fold_2023.joblib

Usage: py -3.13 scripts/train_multimodal_model.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.multimodal import ROLLING_FOLDS, YEARS, feature_groups, load_year  # noqa: E402

OUT = ROOT / "artifacts" / "multimodal_demo_v1"

STAGES = [
    ("packaged_equivalent", ["history", "weather", "gridmet", "terrain"]),
    ("plus_vegetation_roads_cause", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause"]),
    ("plus_thunder_timing", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing"]),
    ("plus_hls", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing", "hls"]),
    ("plus_hls_emit", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing", "hls", "emit"]),
]
PARAMS = {
    "paper_hgb": dict(max_iter=250, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=10.0),
    "regularized_hgb": dict(max_iter=600, learning_rate=0.03, max_leaf_nodes=15, min_samples_leaf=300,
                            l2_regularization=20.0, max_features=0.5),
    "slow_hgb": dict(max_iter=500, learning_rate=0.02, max_leaf_nodes=7, min_samples_leaf=500,
                     l2_regularization=30.0, max_features=0.5),
}


def usable(frame: pd.DataFrame, features: list[str]) -> list[str]:
    """Drop features with no observed values in the fit set (e.g. EMIT before 2022)."""
    return [f for f in features if frame[f].notna().any()]


def make_model(params: dict, features: list[str]) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        **params, early_stopping=True, validation_fraction=0.1, n_iter_no_change=30,
        categorical_features=[f == "state_code" for f in features], random_state=42,
    )


def summarize(y: np.ndarray, s: np.ndarray) -> dict:
    p, r, t = precision_recall_curve(y, s)
    p, r = p[:-1], r[:-1]
    order = np.argsort(-s)
    cap = {f"top_{int(f * 100)}pct": float(y[order[: int(round(len(s) * f))]].sum() / y.sum()) for f in (0.01, 0.05, 0.1, 0.2)}

    def best_p(rmin):
        ok = r >= rmin
        i = np.flatnonzero(ok)[np.argmax(p[ok])]
        return {"precision": float(p[i]), "recall": float(r[i]), "threshold": float(t[i])}

    return {
        "rows": int(len(y)), "positives": int(y.sum()), "prevalence": float(y.mean()),
        "average_precision": float(average_precision_score(y, s)),
        "roc_auc": float(roc_auc_score(y, s)),
        "capture": cap,
        "at_recall_85": best_p(0.85), "at_recall_70": best_p(0.70), "at_recall_50": best_p(0.50),
    }


def block_bootstrap(y, s, blocks, threshold, n=300, seed=42):
    rng = np.random.default_rng(seed)
    ub = np.unique(blocks)
    idx = {b: np.flatnonzero(blocks == b) for b in ub}
    aps, ps, rs = [], [], []
    for _ in range(n):
        take = np.concatenate([idx[b] for b in rng.choice(ub, len(ub), replace=True)])
        yy, ss = y[take], s[take]
        if yy.sum() == 0:
            continue
        aps.append(average_precision_score(yy, ss))
        fl = ss >= threshold
        tp = (fl & (yy == 1)).sum()
        ps.append(tp / max(fl.sum(), 1)); rs.append(tp / yy.sum())
    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    return {"resamples": len(aps), "spatial_blocks": int(len(ub)), "average_precision_ci95": ci(aps),
            "precision_ci95": ci(ps), "recall_ci95": ci(rs)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    years = {y: load_year(y) for y in YEARS}
    groups = feature_groups(years[2023].columns)
    meta_cols = ["sample_id", "cell_id", "issue_date", "year", "state", "latitude", "longitude", "spatial_block100km", "label"]

    results, oof_scores = {}, {}
    for stage, gnames in STAGES:
        features = [f for g in gnames for f in groups[g]]
        for pname, params in PARAMS.items():
            name = f"{stage}__{pname}"
            t0 = time.time()
            parts, fold_ap = [], {}
            for fold in ROLLING_FOLDS:
                fit = pd.concat([years[y] for y in fold["fit_years"]], ignore_index=True)
                check = years[fold["check_year"]]
                ff = usable(fit, features)
                model = make_model(params, ff).fit(fit[ff], fit["label"])
                s = model.predict_proba(check[ff])[:, 1]
                fold_ap[str(fold["check_year"])] = float(average_precision_score(check["label"], s))
                parts.append(s)
            s = np.concatenate(parts)
            y = np.concatenate([years[f["check_year"]]["label"].to_numpy() for f in ROLLING_FOLDS])
            rep = summarize(y, s)
            rep.update(stage=stage, params=pname, groups=gnames, n_features=len(features), fold_average_precision=fold_ap)
            results[name], oof_scores[name] = rep, s
            print(f"{name:48s} AP={rep['average_precision']:.4f} AUC={rep['roc_auc']:.3f} "
                  f"top1%={rep['capture']['top_1pct']:.3f} P@R85={rep['at_recall_85']['precision']:.4f} ({time.time() - t0:.0f}s)", flush=True)

    selected = max(results, key=lambda n: results[n]["average_precision"])
    sel = results[selected]
    features = [f for g in sel["groups"] for f in groups[g]]
    params = PARAMS[sel["params"]]
    print(f"selected {selected}")

    # OOF table for the demo + bootstrap CIs at the recall-85 operating point.
    oof = pd.concat([years[f["check_year"]][meta_cols] for f in ROLLING_FOLDS], ignore_index=True)
    oof["score"] = oof_scores[selected]
    threshold = sel["at_recall_85"]["threshold"]
    sel["bootstrap_at_recall_85"] = block_bootstrap(oof["label"].to_numpy(), oof["score"].to_numpy(),
                                                   oof["spatial_block100km"].to_numpy(), threshold)
    oof.to_csv(OUT / "oof_predictions.csv.gz", index=False, compression="gzip", float_format="%.8g")

    # Fold model that produced the 2023 OOF scores (what-if must match the replay).
    last = ROLLING_FOLDS[-1]
    fit = pd.concat([years[y] for y in last["fit_years"]], ignore_index=True)
    fold_features = usable(fit, features)
    fold_model = make_model(params, fold_features).fit(fit[fold_features], fit["label"])
    check_s = fold_model.predict_proba(years[last["check_year"]][fold_features])[:, 1]
    assert np.allclose(check_s, oof.loc[oof.year == last["check_year"], "score"].to_numpy(), atol=1e-6), "fold refit not deterministic"
    joblib.dump({"model": fold_model, "features": fold_features, "fit_years": last["fit_years"], "threshold": threshold},
                OUT / "model_fold_2023.joblib")

    full = pd.concat(years.values(), ignore_index=True)
    final = make_model(params, features).fit(full[features], full["label"])
    joblib.dump({"model": final, "features": features, "fit_years": list(YEARS), "threshold": threshold,
                 "candidate": selected, "oof_metrics": sel}, OUT / "model_final.joblib")

    evaluation = {
        "protocol": "rolling temporal OOF (fit on prior years, score next year), pooled 2020-2023",
        "excluded_sources": {"data/processed/augmented_multimodal": "label-dependent *_cal and hyperspec_pc* columns (leakage)"},
        "selected": selected, "selection_rule": "max pooled OOF average precision",
        "n_candidates": len(results),
        "selected_threshold_rule": "max precision subject to OOF recall >= 0.85",
        "candidates": results,
    }
    (OUT / "evaluation.json").write_text(json.dumps(evaluation, indent=2), encoding="utf-8")
    print(json.dumps({k: sel[k] for k in ("average_precision", "roc_auc", "capture", "at_recall_85", "bootstrap_at_recall_85")}, indent=1))


if __name__ == "__main__":
    main()
