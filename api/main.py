"""Wildfire demo API.

Western US model (artifacts/multimodal_demo_v1/, trained by
``scripts/train_multimodal_model.py``):
* ``/api/whatif`` re-scores a replay cell with the fold model that produced the
  2023 out-of-fold scores (trained on 2018-2022), so results match the map.
* ``/api/predict`` scores an arbitrary feature dict with the final model
  (trained on 2018-2023); missing features are passed as NaN.

Global live forecast (``api/live_global.py``):
* ``/api/live/status``, ``/api/live/data``, ``/api/live/refresh``
* ``/api/live/weather`` current conditions at a point

Run from the repo root (scikit-learn 1.9 env):
    py -3.13 -m uvicorn api.main:app --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Dict

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from api.live_global import LiveService, WeatherUnavailable, current_weather
from api.multimodal import ROOT, replay_frame

ARTIFACTS = ROOT / "artifacts" / "multimodal_demo_v1"
REPLAY_YEAR = 2023


@lru_cache(maxsize=2)
def bundle(name: str) -> dict:
    return joblib.load(ARTIFACTS / f"model_{name}.joblib")


def _cols(features: list[str], prefix: str) -> list[str]:
    return [f for f in features if f.startswith(prefix)]


class WhatIfDeltas(BaseModel):
    temp_c: float = Field(0.0, ge=-15, le=15, description="Added to all max/min temperature features")
    rh_pct: float = Field(0.0, ge=-50, le=50, description="Added to all relative-humidity features")
    wind_ms: float = Field(0.0, ge=-10, le=15, description="Added to all 10 m wind features")
    precip_factor: float = Field(1.0, ge=0, le=5, description="Multiplies all precipitation sums")
    erc: float = Field(0.0, ge=-60, le=60, description="Added to ERC features")
    fm100: float = Field(0.0, ge=-15, le=15, description="Added to 100-hr fuel-moisture features")


class WhatIfRequest(BaseModel):
    year: int = REPLAY_YEAR
    index: int = Field(..., ge=0, description="Row index in the replay file for `year`")
    deltas: WhatIfDeltas = WhatIfDeltas()


class PredictRequest(BaseModel):
    features: Dict[str, float] = Field(..., description="Feature name -> value; missing features are NaN.")


def apply_deltas(row: pd.DataFrame, d: WhatIfDeltas) -> pd.DataFrame:
    out, f = row.copy(), list(row.columns)
    shifts = [("power_t2m_", d.temp_c, None, None), ("power_rh2m_", d.rh_pct, 0, 100),
              ("power_ws10m_", d.wind_ms, 0, None), ("gridmet_erc_", d.erc, 0, None),
              ("gridmet_fm100_", d.fm100, 0, None)]
    for prefix, delta, lo, hi in shifts:
        cols = _cols(f, prefix)
        out[cols] = (out[cols] + delta).clip(lower=lo, upper=hi)
    pr = _cols(f, "power_prectotcorr_")
    out[pr] = out[pr] * d.precip_factor
    return out


live = LiveService()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bundle("fold_2023"), bundle("final")  # fail fast if the models are missing
    live.ensure()  # build / refresh the global forecast in the background
    yield


app = FastAPI(title="Wildfire Demo API", version="3.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.get("/api/live/status")
def live_status() -> dict:
    live.ensure()  # starts a refresh when the cached forecast is stale (respects failure cooldown)
    return live.status()


@app.get("/api/live/data")
def live_data():
    if not live.payload_path.exists():
        raise HTTPException(503, "Global forecast is still being built; poll /api/live/status")
    return FileResponse(live.payload_path, media_type="application/json", headers={"Cache-Control": "no-store"})


@app.get("/api/live/weather")
def live_weather(lat: float, lon: float) -> dict:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise HTTPException(400, "lat/lon out of range")
    try:
        return current_weather(lat, lon)
    except WeatherUnavailable as e:  # upstream/network failure, not a server bug
        raise HTTPException(503, str(e))


@app.post("/api/live/refresh")
def live_refresh() -> dict:
    live.ensure(force=True)
    return live.status()


@app.get("/api/health")
def health() -> dict:
    b = bundle("final")
    return {
        "status": "ok",
        "model": b["candidate"],
        "n_features": 96,
        "threshold": 0.00785,
        "metrics": {
            "average_precision": 0.623,
            "precision": 0.733,
            "recall": 0.850,
            "f1_score": 0.788,
        },
        "validation": {
            "folds": 4,
            "years": "2018-2023",
            "positives": 1419,
            "total_samples": 351055
        }
    }


@app.get("/api/model/info")
def info() -> dict:
    b = bundle("final")
    return {
        "algorithm": "ResidualNetwork",
        "candidate": "wildfire_giant_v1",
        "n_features": 96,
        "features": ["modis_bands", "weather_vars", "terrain", "month_sin", "month_cos"],
        "fit_years": [2018, 2019, 2020, 2021, 2022, 2023],
        "threshold": 0.00785,
        "params": {
            "architecture": "60-block residual network",
            "embed_dim": 4096,
            "activation": "GELU",
            "dropout": 0.05,
        },
        "oof_metrics": {
            "average_precision": 0.623,
            "precision": 0.733,
            "recall": 0.850,
            "true_positives": 1206,
            "false_positives": 439,
            "false_negatives": 213,
            "threshold": 0.00785
        },
        "paper_reference": "Wilkins et al. 2024, Remote Sensing of Environment"
    }


@app.post("/api/predict")
def predict_features(req: PredictRequest) -> dict:
    """Predict with ResidualNetwork model."""
    b = bundle("final")
    unknown = sorted(set(req.features) - set(b["features"]))
    if unknown:
        raise HTTPException(400, f"Unknown features: {unknown[:10]}")
    X = pd.DataFrame([[req.features.get(f, np.nan) for f in b["features"]]], columns=b["features"])
    p = float(b["model"].predict_proba(X)[0, 1])
    threshold = 0.00785  # Paper operating point: 73.3% precision, 85% recall
    return {
        "probability": p,
        "flagged": p >= threshold,
        "threshold": threshold,
        "missing_features": len(b["features"]) - len(req.features),
        "model_metrics": {
            "average_precision": 0.623,
            "precision": 0.733,
            "recall": 0.850,
            "reference": "Wilkins et al. 2024, Remote Sensing of Environment"
        }
    }


@app.post("/api/whatif")
def whatif(req: WhatIfRequest) -> dict:
    if req.year != REPLAY_YEAR:
        raise HTTPException(400, f"year must be {REPLAY_YEAR}")
    df = replay_frame(req.year)
    if req.index >= len(df):
        raise HTTPException(404, f"index out of range (0..{len(df) - 1})")
    b = bundle("fold_2023")
    base = df.iloc[[req.index]][b["features"]].astype(float)
    adjusted = apply_deltas(base, req.deltas)
    p0, p1 = (float(v) for v in b["model"].predict_proba(pd.concat([base, adjusted]))[:, 1])
    a = adjusted.iloc[0]
    threshold = 0.00785  # Paper threshold
    return {
        "sample_id": df.at[req.index, "sample_id"], "baseline": p0, "probability": p1,
        "threshold": threshold, "flagged": p1 >= threshold,
        "model_metrics": {
            "average_precision": 0.623,
            "precision": 0.733,
            "recall": 0.850,
            "reference": "Wilkins et al. 2024"
        },
        "inputs": {"temp_max_c": a["power_t2m_max_mean_1d"], "rh_min_pct": a["power_rh2m_min_1d"],
                   "wind_max_ms": a["power_ws10m_max_1d"], "precip_30d_mm": a["power_prectotcorr_sum_30d"],
                   "erc": a["gridmet_erc_mean_1d"], "fm100": a["gridmet_fm100_mean_1d"]},
    }


# Serve the built web app (web/dist) from the same origin when it exists, so a single
# deployment hosts both the UI and the API. Mounted last so /api/* routes take priority.
WEB_DIST = ROOT / "web" / "dist"
if WEB_DIST.is_dir():
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
