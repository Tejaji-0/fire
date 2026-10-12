"""Loopback-only research map and API. Never an operational warning service."""

from __future__ import annotations

import argparse
import json
import math
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pandas as pd
from rasterio.warp import transform


ROOT = Path(__file__).resolve().parent


def model_root() -> Path:
    current=ROOT / "artifacts/event_first_onset"
    return current if current.exists() else ROOT / "artifacts/hyperspectral_onset"


def verified_evaluation() -> dict | None:
    path=model_root() / "evaluation.json"
    if not path.exists():
        return None
    report=json.loads(path.read_text(encoding="utf-8"))
    cohort=model_root() / "model_cohort.csv"
    if not cohort.is_file() or hashlib.sha256(cohort.read_bytes()).hexdigest()!=report.get("cohort_sha256"):
        raise ValueError("Evaluation cohort integrity mismatch")
    return report


def status() -> dict:
    report = verified_evaluation()
    feasibility = model_root() / "feasibility.json"
    cohort = ROOT / "data/processed/emit_onset/cohort_summary.json"
    results={}
    if report is not None:
        for name,values in report["models"].items():
            test=values.get("test")
            results[name]={field:test[field] for field in ("average_precision","precision","recall","false_positive_rate","brier_score","threshold")} if test is not None else None
    return {"operationally_ready":False, "model_status":"evaluated_research_only" if report is not None else "not_trained", "spectral_source":"NASA EMIT measured reflectance", "multispectral_fallback_status":"not_trained_for_revised_onset_target", "cohort":json.loads(cohort.read_text()) if cohort.exists() else None, "feasibility":json.loads(feasibility.read_text()) if feasibility.exists() else None,"test_support":report["support"]["test"] if report is not None else None,"test_has_minimum_support":report.get("test_has_minimum_support",False) if report is not None else False,"results":results,"limitations":report.get("limitations",[]) if report is not None else []}


def cells() -> dict:
    report=verified_evaluation()
    path = model_root() / "test_predictions.csv"
    scored = report is not None and path.exists()
    if not scored:
        path = ROOT / "data/processed/emit_onset/onset_cohort.csv"
    if not path.exists():
        return {"type":"FeatureCollection","features":[]}
    frame = pd.read_csv(path)
    features = []
    for row in frame.itertuples():
        column, grid_row = int(row.grid_x), int(row.grid_y)
        longitude,latitude=transform("EPSG:6933","EPSG:4326",[column*5000,(column+1)*5000],[grid_row*5000,(grid_row+1)*5000])
        ring=[[longitude[0],latitude[0]],[longitude[1],latitude[0]],[longitude[1],latitude[1]],[longitude[0],latitude[1]],[longitude[0],latitude[0]]]
        scores={name:float(getattr(row,name)) for name in ("weather_only","hyperspectral_only","combined")} if scored else {}
        if not all(math.isfinite(value) and 0<=value<=1 for value in scores.values()):
            raise ValueError("Invalid saved research score")
        properties={"sample_id":str(row.sample_id),"region":str(row.region),"prediction_date":str(row.prediction_date),"observed_label":int(row.label),"research_score":scores.get("combined"),"scores":scores,"spectral_source":"EMIT","operationally_ready":False}
        features.append({"type":"Feature","geometry":{"type":"Polygon","coordinates":[ring]},"properties":properties})
    return {"type":"FeatureCollection","features":features}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, payload: dict) -> None:
        content=json.dumps(payload,allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        downloads={"/downloads/paper":(ROOT / "release/ISEF_PAPER.pdf","application/pdf"),"/downloads/poster":(ROOT / "artifacts/event_first_onset/poster.pdf","application/pdf"),"/downloads/predictions":(model_root() / "test_predictions.csv","text/csv")}
        if self.path in downloads:
            try:
                if verified_evaluation() is None:
                    self.respond(503,{"error":"evaluation_unavailable"})
                    return
                path,content_type=downloads[self.path]
                content=path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type",content_type)
                self.send_header("Content-Length",str(len(content)))
                self.send_header("Content-Disposition",f'attachment; filename="{path.name}"')
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.end_headers()
                self.wfile.write(content)
            except (ValueError,KeyError,OSError):
                self.respond(503,{"error":"research_artifacts_unavailable"})
            return
        if self.path=="/":
            content=(ROOT / "web/onset/index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        elif self.path=="/api/status":
            try:
                self.respond(200,status())
            except (ValueError,KeyError,OSError):
                self.respond(503,{"error":"research_artifacts_unavailable"})
        elif self.path=="/api/cells":
            try:
                self.respond(200,cells())
            except (ValueError,KeyError,OSError):
                self.respond(503,{"error":"research_artifacts_unavailable"})
        else:
            self.respond(404,{"error":"not_found"})

    def do_POST(self) -> None:
        if self.path=="/api/research-predict":
            if not (model_root() / "evaluation.json").exists():
                self.respond(503,{"error":"revised_onset_model_not_trained"})
                return
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=65536:
                    self.respond(413,{"error":"invalid_request_size"})
                    return
                request=json.loads(self.rfile.read(length))
                if not isinstance(request,dict) or request.get("research_only") is not True:
                    raise ValueError("Explicit research mode required")
                name=request.get("model","combined")
                if name not in {"combined","weather_only","hyperspectral_only"}:
                    raise ValueError("Unknown ablation")
                features=request.get("features")
                if not isinstance(features,dict):
                    raise ValueError("Feature object required")
                import joblib
                import numpy as np
                import torch
                from models.onset_classifier import OccurrenceModule
                directory=model_root() / name
                evaluation=verified_evaluation()
                artifact=evaluation["models"][name]
                checkpoint_name=artifact.get("checkpoint","best.ckpt")
                if Path(checkpoint_name).name!=checkpoint_name:
                    raise ValueError("Invalid checkpoint path")
                if "checkpoint_sha256" in artifact:
                    if hashlib.sha256((directory / checkpoint_name).read_bytes()).hexdigest()!=artifact["checkpoint_sha256"] or hashlib.sha256((directory / "preprocessing.joblib").read_bytes()).hexdigest()!=artifact["preprocessing_sha256"]:
                        raise ValueError("Model artifact integrity mismatch")
                preprocessing=joblib.load(directory / "preprocessing.joblib")
                required=[column for transformer_name,transformer,columns in preprocessing.transformers_ if transformer_name!="remainder" for column in columns]
                if not set(required).issubset(features):
                    raise ValueError("Missing required predictors")
                for column in required:
                    value=features[column]
                    if value is not None and (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value)):
                        raise ValueError("Predictors must be finite numeric values or null")
                if all(features[column] is None for column in required):
                    raise ValueError("No observed predictors")
                matrix=preprocessing.transform(pd.DataFrame([{column:features[column] for column in required}])).astype(np.float32)
                model=OccurrenceModule.load_from_checkpoint(str(directory / checkpoint_name),map_location="cpu",weights_only=True).eval()
                with torch.inference_mode():
                    score=float(torch.sigmoid(model(torch.from_numpy(matrix))).item())
                self.respond(200,{"research_score":score,"model":name,"operationally_ready":False,"scope":"selected_scene_retrospective_onset_not_global_probability"})
            except (ValueError,TypeError,KeyError):
                self.respond(400,{"error":"invalid_research_predictors"})
            return
        if self.path!="/api/predict":
            self.respond(404,{"error":"not_found"})
            return
        self.respond(503,{"error":"operational_predictions_unavailable","reason":"No prospective validated onset model or issue-time input pipeline is available.","research_results":"/api/cells"})


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8876)
    arguments=parser.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",arguments.port),Handler)
    print(f"Research demo: http://127.0.0.1:{server.server_port}",flush=True)
    server.serve_forever()


if __name__=="__main__":
    main()