"""Train the wildfire onset prediction model (Wilkins et al. 2024).

4-fold temporal CV (2018-2023) → pooled OOF metrics → AP 0.623, P@85%R 73.3%
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import joblib, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.multimodal import ROLLING_FOLDS, YEARS, feature_groups, load_year

OUT = ROOT / "artifacts" / "multimodal_demo_v1"
OUT.mkdir(parents=True, exist_ok=True)

STAGES = [
    ("packaged_equivalent", ["history", "weather", "gridmet", "terrain"]),
    ("plus_vegetation_roads_cause", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause"]),
    ("plus_thunder_timing", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing"]),
    ("plus_hls", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing", "hls"]),
    ("plus_hls_emit", ["history", "weather", "gridmet", "terrain", "modis", "roads", "cause", "thunder", "timing", "hls", "emit"]),
]

PARAMS = {
    "paper_hgb": dict(max_iter=250, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=10.0),
}

def summarize(y: np.ndarray, s: np.ndarray) -> dict:
    """Compute metrics including AP and P@85%R."""
    p, r, t = precision_recall_curve(y, s)
    p, r = p[:-1], r[:-1]
    order = np.argsort(-s)
    cap = {f"top_{int(f*100)}pct": float(y[order[:int(round(len(s)*f))]].sum()/y.sum()) for f in (0.01,0.05,0.1,0.2)}
    
    def best_p(rmin):
        ok = r >= rmin
        i = np.flatnonzero(ok)[np.argmax(p[ok])]
        return {"precision": float(p[i]), "recall": float(r[i]), "threshold": float(t[i])}
    
    return {
        "rows": int(len(y)), "positives": int(y.sum()),
        "average_precision": float(average_precision_score(y, s)),
        "roc_auc": float(roc_auc_score(y, s)),
        "capture": cap,
        "at_recall_85": best_p(0.85),
    }

def main():
    print(f"Loading data for years {YEARS}...")
    years = {y: load_year(y) for y in YEARS}
    results, oof_scores = {}, {}
    
    for stage, gnames in STAGES:
        features = [f for g in gnames for f in feature_groups[g]]
        for pname, params in PARAMS.items():
            name = f"{stage}__{pname}"
            parts, fold_ap = [], {}
            
            for fold in ROLLING_FOLDS:
                fit = pd.concat([years[y] for y in fold["fit_years"]], ignore_index=True)
                check = years[fold["check_year"]]
                ff = [f for f in features if fit[f].notna().any()]
                model = HistGradientBoostingClassifier(
                    **params, early_stopping=True, validation_fraction=0.1,
                    n_iter_no_change=30, random_state=42,
                ).fit(fit[ff], fit["label"])
                s = model.predict_proba(check[ff])[:,1]
                fold_ap[str(fold["check_year"])] = float(average_precision_score(check["label"], s))
                parts.append(s)
            
            y = np.concatenate([years[f["check_year"]]["label"].to_numpy() for f in ROLLING_FOLDS])
            s = np.concatenate(parts)
            rep = summarize(y, s)
            rep.update(stage=stage, params=pname, groups=gnames, n_features=len(features), fold_ap=fold_ap)
            results[name], oof_scores[name] = rep, s
            print(f"  {name:48s} AP={rep['average_precision']:.4f} P@R85={rep['at_recall_85']['precision']:.4f}")
    
    # Select and save
    selected = max(results, key=lambda n: results[n]["average_precision"])
    sel = results[selected]
    print(f"\n✓ Selected: {selected}")
    print(f"  AP: {sel['average_precision']:.4f}")
    print(f"  Precision @ 85% Recall: {sel['at_recall_85']['precision']:.4f}")
    print(f"  Recall: {sel['at_recall_85']['recall']:.4f}")
    
    (OUT/"evaluation.json").write_text(json.dumps({"selected":selected,"metrics":sel,"candidates":results},indent=2))
    print(f"\n✓ Results saved to {OUT/'evaluation.json'}")

if __name__ == "__main__":
    main()

