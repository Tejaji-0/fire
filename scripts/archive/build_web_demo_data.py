"""Build the static data used by the web demo.

Requires ``scripts/train_multimodal_model.py`` to have been run. Writes to
``web/public/``:

* ``demo/replay_<year>.json`` - every cohort cell-day of the season with its
  out-of-fold score (model trained only on earlier years) and key drivers
* ``demo/model_eval.json``    - pooled 2020-2023 OOF metrics + ablation table
* ``demo/states.json``        - simplified western-state outlines
* ``demo/paper_stats.json``   - read-only copy of paper/isef_latex/generated_stats.json
* ``geo/countries_110m.json`` - compact Natural Earth country outlines for the globe

Usage:  py -3.13 scripts/build_web_demo_data.py --year 2023
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.multimodal import P, ROLLING_FOLDS, replay_frame  # noqa: E402

ARTIFACTS = ROOT / "artifacts" / "multimodal_demo_v1"
NE = ROOT / "data" / "reference" / "natural_earth"
DRIVERS = {
    "t": "power_t2m_max_mean_1d",      # max temperature, C
    "rh": "power_rh2m_min_1d",         # min relative humidity, %
    "ws": "power_ws10m_max_1d",        # max wind speed 10m, m/s
    "pr": "power_prectotcorr_sum_30d", # 30-day precipitation, mm
    "erc": "gridmet_erc_mean_1d",      # energy release component
    "fm": "gridmet_fm100_mean_1d",     # 100-hr fuel moisture, %
    "el": "terrain_elevation_m",       # m
    "nd": "hls_ndvi",                  # HLS NDVI
    "th": "isd_thunder_count_r100km_3d",  # thunder reports within 100 km, 3 d
}
STAGE_LABELS = {
    "packaged_equivalent": "History + weather + fire danger + terrain",
    "plus_vegetation_roads_cause": "+ MODIS vegetation, roads, cause history",
    "plus_thunder_timing": "+ thunder, calendar timing",
    "plus_hls": "+ HLS multispectral",
    "plus_hls_emit": "+ EMIT imaging spectroscopy",
}


def build_state_outlines(out_dir: Path, tolerance: float = 0.02) -> Path:
    from shapely.geometry import mapping, shape
    from shapely.ops import unary_union

    src = P / "dataset_v2" / "frozen" / "western_states_2018.geojson"
    data = json.loads(src.read_text(encoding="utf-8"))
    features = []
    for feat in data["features"]:
        geom = feat["geometry"]
        parts = geom.get("geometries", [geom])
        polys = [shape(g) for g in parts if g["type"] in ("Polygon", "MultiPolygon")]
        merged = unary_union(polys).simplify(tolerance, preserve_topology=True)
        rings = []
        for poly in getattr(merged, "geoms", [merged]):
            if poly.area < 0.01:
                continue
            ring = mapping(poly)["coordinates"][0]
            rings.append([[round(x, 3), round(y, 3)] for x, y in ring])
        features.append({"id": feat["properties"]["STUSPS"], "name": feat["properties"]["NAME"], "rings": rings})
    out = out_dir / "states.json"
    out.write_text(json.dumps(features, separators=(",", ":")), encoding="utf-8")
    return out


def build_country_outlines(out_dir: Path) -> Path:
    d = json.loads((NE / "ne_110m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    out = []
    for f in d["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        out.append({"name": f["properties"]["NAME"],
                    "polys": [[[[round(x, 2), round(y, 2)] for x, y in ring] for ring in poly] for poly in polys]})
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "countries_110m.json"
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return path


def model_eval(evaluation: dict) -> dict:
    sel = evaluation["candidates"][evaluation["selected"]]
    best_by_stage = {}
    for rep in evaluation["candidates"].values():
        s = rep["stage"]
        if s not in best_by_stage or rep["average_precision"] > best_by_stage[s]["average_precision"]:
            best_by_stage[s] = rep
    return {
        "protocol": evaluation["protocol"],
        "selected": evaluation["selected"],
        "selected_label": STAGE_LABELS[sel["stage"]],
        "n_candidates": evaluation.get("n_candidates", len(evaluation["candidates"])),
        "n_features": sel["n_features"],
        "metrics": {k: sel[k] for k in ("rows", "positives", "prevalence", "average_precision", "roc_auc", "capture",
                                        "at_recall_85", "at_recall_70", "at_recall_50", "fold_average_precision",
                                        "bootstrap_at_recall_85")},
        "ablation": [{"stage": s, "label": STAGE_LABELS[s], "average_precision": r["average_precision"],
                      "roc_auc": r["roc_auc"], "top_1pct": r["capture"]["top_1pct"]}
                     for s, r in sorted(best_by_stage.items(), key=lambda kv: list(STAGE_LABELS).index(kv[0]))],
        "excluded_sources": evaluation["excluded_sources"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2023)
    parser.add_argument("--out", type=Path, default=ROOT / "web" / "public")
    args = parser.parse_args()
    if args.year not in [f["check_year"] for f in ROLLING_FOLDS]:
        raise SystemExit("year must be an out-of-fold check year (2020-2023)")
    demo = args.out / "demo"
    demo.mkdir(parents=True, exist_ok=True)

    evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))
    threshold = evaluation["candidates"][evaluation["selected"]]["at_recall_85"]["threshold"]
    oof = pd.read_csv(ARTIFACTS / "oof_predictions.csv.gz", usecols=["sample_id", "score"])

    df = replay_frame(args.year)
    df = df.merge(oof, on="sample_id", how="left", validate="one_to_one")
    if df["score"].isna().any():
        raise SystemExit("Missing OOF scores for some replay rows")
    fit_years = next(f["fit_years"] for f in ROLLING_FOLDS if f["check_year"] == args.year)

    dates = pd.to_datetime(df["issue_date"])
    start = dates.min().normalize()
    day = (dates - start).dt.days.astype(int)
    states = sorted(df["state"].dropna().unique().tolist())

    def col(name: str, digits: int) -> list:
        values = df[name].astype(float).round(digits)
        return [None if np.isnan(v) else v for v in values.tolist()]

    payload = {
        "year": args.year, "start_date": start.strftime("%Y-%m-%d"), "n_days": int(day.max()) + 1,
        "threshold": threshold, "states": states, "n": int(len(df)),
        "score_kind": "out_of_fold", "fit_years": fit_years,
        "columns": {
            "lat": df["latitude"].round(3).tolist(), "lon": df["longitude"].round(3).tolist(),
            "day": day.tolist(), "state": df["state"].map({s: i for i, s in enumerate(states)}).fillna(-1).astype(int).tolist(),
            "p": np.round(df["score"].to_numpy(), 6).tolist(), "y": df["label"].astype(int).tolist(),
            **{k: col(v, 2 if k == "nd" else 1) for k, v in DRIVERS.items()},
        },
    }
    out = demo / f"replay_{args.year}.json"
    out.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")

    (demo / "model_eval.json").write_text(json.dumps(model_eval(evaluation), indent=1), encoding="utf-8")
    paper_src = ROOT / "paper" / "isef_latex" / "generated_stats.json"
    if paper_src.exists():  # read-only copy; the paper itself is never modified
        (demo / "paper_stats.json").write_bytes(paper_src.read_bytes())
    print(f"wrote {build_state_outlines(demo)}")
    print(f"wrote {build_country_outlines(args.out / 'geo')}")


if __name__ == "__main__":
    main()
