"""Finish controls, research fitting and reporting after positive extraction."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd


def verify_candidate_completion(root: Path) -> None:
    matches=pd.read_csv(root / "pre_forecast_scene_matches.csv",dtype={"event_id":str})
    files=list((root / "spectral_candidates").glob("*.csv"))
    if matches.empty or not files:
        raise ValueError("No complete matched-candidate extraction is available.")
    observed=pd.concat([pd.read_csv(path,usecols=["event_id"],dtype={"event_id":str}) for path in files],ignore_index=True)
    if observed.event_id.duplicated().any() or set(observed.event_id)!=set(matches.event_id):
        raise ValueError("Matched-candidate extraction is incomplete or duplicated; do not fit partial data.")


def main() -> None:
    root=Path(__file__).resolve().parents[1]
    verify_candidate_completion(root / "data/processed/event_first_onset")
    subprocess.run([sys.executable,"-u","-m","data.pipeline.build_event_first_controls"],cwd=root,check=True)
    subprocess.run([sys.executable,"-m","data.pipeline.label_emit_onset","--skip-index"],cwd=root,check=True)
    started=time.time()
    training=subprocess.run([sys.executable,"-u","train_event_first_onset.py"],cwd=root)
    if training.returncode:
        gate=root / "artifacts/event_first_onset/feasibility.json"
        if not gate.exists() or gate.stat().st_mtime<started or json.loads(gate.read_text()).get("training_ready") is not False:
            raise RuntimeError("Research fitting failed; inspect the task output. No successful model completion is claimed.")
    subprocess.run([sys.executable,"-m","scripts.report_event_first_study"],cwd=root,check=True)
    print("Event-first research work finalized. Operational release remains blocked; see production_readiness.json.",flush=True)


if __name__=="__main__":
    main()