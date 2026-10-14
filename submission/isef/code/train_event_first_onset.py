"""Train event-enriched research models; never infer operational readiness from them."""

from __future__ import annotations

import hashlib
import argparse
import json
import sqlite3
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytorch_lightning as pl
import torch
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, TensorDataset

from data.pipeline.extract_emit_onset import SPECTRAL, WEATHER
from data.pipeline.match_onsets_to_emit import quiet
from models.onset_classifier import OccurrenceModule, metrics, select_threshold


def assemble_pairs(root: Path) -> tuple[pd.DataFrame,list[dict]]:
    matches=pd.read_csv(root / "pre_forecast_scene_matches.csv")
    files=sorted((root / "spectral_candidates").glob("*.csv"))
    if not files:
        raise ValueError("No extracted positives.")
    candidates=pd.concat([pd.read_csv(path) for path in files],ignore_index=True)
    if candidates.event_id.duplicated().any() or set(candidates.event_id)!=set(matches.event_id):
        raise ValueError("Positive extraction is incomplete, stale or duplicated; refusing training.")
    positives=candidates.loc[candidates.spectral_quality_pass.eq(True)].copy()
    groups=[]
    exclusions=[]
    for positive in positives.to_dict("records"):
        path=root / "control_candidates" / f"{positive['event_id']}.csv"
        controls=pd.read_csv(path) if path.exists() else pd.DataFrame()
        if len(controls):
            controls=controls.loc[controls.spectral_quality_pass.eq(True) & controls.no_firms_in_outcome_window.eq(True) & controls.quiet_30d_neighborhood.eq(True)].sort_values("sample_id").drop_duplicates(["grid_x","grid_y","prediction_date"]).head(2)
        if len(controls)<2:
            exclusions.append({"event_id":positive["event_id"],"reason":"fewer_than_two_verified_same_scene_controls"})
            continue
        if not controls.scene_id.eq(positive["scene_id"]).all() or not controls.prediction_date.eq(positive["prediction_date"]).all():
            raise ValueError("Control context does not match its anchor.")
        controls=controls.copy()
        controls["observed_onset_date"]=positive["observed_onset_date"]
        groups.append(pd.concat([pd.DataFrame([positive]),controls],ignore_index=True))
    if not groups:
        raise ValueError("No complete matched groups.")
    return pd.concat(groups,ignore_index=True),exclusions


def grouped_partition(frame: pd.DataFrame) -> pd.DataFrame:
    anchors=frame.loc[frame.label.eq(1)].reset_index(drop=True)
    columns=anchors.grid_x.to_numpy()
    rows=anchors.grid_y.to_numpy()
    days=pd.to_datetime(anchors.observed_onset_date).map(pd.Timestamp.toordinal).to_numpy()
    nearby=(np.abs(columns[:,None]-columns[None,:])<=1)&(np.abs(rows[:,None]-rows[None,:])<=1)&(np.abs(days[:,None]-days[None,:])<=7)
    scenes=anchors.scene_id.to_numpy()
    adjacency=nearby | (scenes[:,None]==scenes[None,:])
    anchor_indices={event_id:index for index,event_id in enumerate(anchors.event_id)}
    for _,members in frame.groupby(["grid_x","grid_y"]):
        indices=[anchor_indices[event_id] for event_id in members.event_id.unique()]
        adjacency[np.ix_(indices,indices)]=True
    _,components=connected_components(csr_matrix(adjacency),directed=False)
    assignment={}
    identifiers={}
    for component in np.unique(components):
        ids=sorted(anchors.loc[components==component,"event_id"])
        identifier=hashlib.sha256(("42:"+":".join(ids)).encode()).hexdigest()
        bucket=int(identifier[:8],16)%5
        assignment.update({identifier:"validation" if bucket==0 else "train" for identifier in ids})
        identifiers.update({event_id:identifier for event_id in ids})
    return pd.DataFrame({"split":frame.event_id.map(assignment),"split_group":frame.event_id.map(identifiers)},index=frame.index)


def grouped_split(frame: pd.DataFrame) -> pd.Series:
    return grouped_partition(frame)["split"]


def isolated_test_cohort(frame: pd.DataFrame, connection: sqlite3.Connection) -> tuple[pd.DataFrame,list[dict]]:
    kept=[]
    excluded=[]
    for record in frame.to_dict("records"):
        issue=pd.Timestamp(record["prediction_date"])
        column,row=int(record["grid_x"]),int(record["grid_y"])
        onset=connection.execute("SELECT MIN(event_date) FROM events WHERE grid_x=? AND grid_y=? AND event_date>=? AND event_date<?",(column,row,issue.date().isoformat(),(issue+pd.Timedelta(days=7)).date().isoformat())).fetchone()[0]
        if not quiet(connection,column,row,issue) or (onset is not None and not quiet(connection,column,row,pd.Timestamp(onset))):
            excluded.append({"sample_id":record["sample_id"],"reason":"not_quiet_or_ambiguous_nonisolated_future_fire"})
            continue
        record["label"]=int(onset is not None)
        kept.append(record)
    return pd.DataFrame(kept,columns=frame.columns),excluded


def has_minimum_test_support(test: pd.DataFrame) -> bool:
    return bool(len(test)>=100 and test.label.sum()>=20 and test.label.nunique()==2)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate-only",action="store_true",help="Recover evaluation from the saved cohort, preprocessing and unambiguous checkpoints without fitting.")
    arguments=parser.parse_args()
    root=Path("data/processed/event_first_onset")
    output=Path("artifacts/event_first_onset")
    output.mkdir(parents=True,exist_ok=True)
    if (output / "evaluation.json").exists():
        raise ValueError("An evaluated run already exists. Preserve it before defining a new experiment.")
    if arguments.evaluate_only:
        frame=pd.read_csv(output / "model_cohort.csv")
        saved_gate=json.loads((output / "feasibility.json").read_text(encoding="utf-8"))
        exclusions=saved_gate["excluded_positive_groups"]
        test=frame.loc[frame.split.eq("test")].copy()
    else:
        frame,exclusions=assemble_pairs(root)
        frame[["split","split_group"]]=grouped_partition(frame)
        test_source=pd.read_csv("data/processed/emit_onset/onset_cohort.csv")
        test=test_source.loc[pd.to_datetime(test_source.prediction_date).dt.year.eq(2024)].copy()
        database=Path("data/processed/emit_onset/firms_5km.sqlite").resolve()
        with sqlite3.connect(f"file:{database.as_posix()}?mode=ro",uri=True) as connection:
            test,test_exclusions=isolated_test_cohort(test,connection)
        (output / "test_label_exclusions.json").write_text(json.dumps(test_exclusions,indent=2),encoding="utf-8")
        test["split"]="test"
        test["split_group"]="test:"+test.scene_id.astype(str)
        frame=pd.concat([frame,test],ignore_index=True)
        frame.to_csv(output / "model_cohort.csv",index=False)
    splits={name:frame.loc[frame.split.eq(name)].copy() for name in ("train","validation","test")}
    gate={"training_ready":all(len(splits[name])>=30 and splits[name].label.sum()>=5 and splits[name].label.nunique()==2 and splits[name].split_group.nunique()>=(5 if name=="train" else 3) for name in ("train","validation")),"operationally_ready":False,"support":{name:{"rows":len(rows),"positives":int(rows.label.sum()),"scenes":int(rows.scene_id.nunique()),"groups":int(rows.split_group.nunique())} for name,rows in splits.items()},"excluded_positive_groups":exclusions}
    if arguments.evaluate_only:
        if gate!=saved_gate or frame.sample_id.duplicated().any():
            raise ValueError("Saved cohort does not match the original support gate.")
    else:
        (output / "feasibility.json").write_text(json.dumps(gate,indent=2),encoding="utf-8")
    if not gate["training_ready"]:
        raise ValueError(f"Insufficient independent training/validation support: {gate['support']}")
    if set(splits["train"].scene_id)&set(splits["validation"].scene_id) or set(splits["train"].scene_id)&set(test.scene_id):
        raise ValueError("Shared imagery crosses a model split.")
    if not arguments.evaluate_only:
        metadata=json.loads((Path("data/processed/emit_onset/scenes") / f"{splits['train'].iloc[0].scene_id}.json").read_text())
        wavelengths=metadata["metadata"]["reflectance_wavelengths"]
        bands=[name for name,wavelength in zip(SPECTRAL,wavelengths) if (450<=wavelength<=1300 or 1500<=wavelength<=1750 or 2100<=wavelength<=2400) and splits["train"][name].notna().any()]
    weather=WEATHER+["precipitation_30d"]
    report={"scope":"event_enriched_vegetation_onset_research_not_wildfire_only","operationally_ready":False,"support":gate["support"],"models":{},"test_has_minimum_support":has_minimum_test_support(test),"limitations":["FIRMS type-0 vegetation fires are not independently confirmed wildfires.","Scene and proximity groups are proxies, not verified incident identities.","Validation is event-matched and enriched; its precision is not deployment precision.","The available 2024 scene sample is not geographically representative worldwide.","Satellite observation coverage and issue-time feature availability are not independently certified.","Prospective testing, operational calibration and response procedures are absent."]}
    prediction_columns=["sample_id","scene_id","region","grid_x","grid_y","longitude","latitude","prediction_date","label"]
    predictions=test[prediction_columns].copy()
    for ablation in ("weather_only","hyperspectral_only","combined"):
        directory=output / ablation
        if arguments.evaluate_only:
            checkpoints=list(directory.glob("best*.ckpt"))
            if len(checkpoints)!=1:
                raise ValueError(f"Expected exactly one saved checkpoint for {ablation}.")
            best_model_path=str(checkpoints[0])
            preprocessing=joblib.load(directory / "preprocessing.joblib")
        else:
            transformers=[]
            if ablation!="hyperspectral_only":
                transformers.append(("weather",Pipeline([("impute",SimpleImputer(strategy="median",add_indicator=True)),("scale",StandardScaler())]),weather))
            if ablation!="weather_only":
                transformers.append(("spectra",Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler()),("pca",PCA(n_components=min(12,len(bands),len(splits["train"])-1),random_state=42))]),bands))
            preprocessing=ColumnTransformer(transformers)
            preprocessing.fit(splits["train"])
        matrices={name:preprocessing.transform(rows).astype(np.float32) for name,rows in splits.items() if len(rows)}
        labels={name:rows.label.to_numpy(dtype=np.float32) for name,rows in splits.items()}
        if any(not np.isfinite(values).all() for values in matrices.values()):
            raise ValueError("Nonfinite preprocessed model inputs.")
        if not arguments.evaluate_only:
            directory.mkdir(exist_ok=True)
            joblib.dump(preprocessing,directory / "preprocessing.joblib")
            pl.seed_everything(42,workers=True)
            checkpoint=pl.callbacks.ModelCheckpoint(dirpath=directory,filename="best",monitor="val_loss",mode="min")
            loaders={name:DataLoader(TensorDataset(torch.from_numpy(matrices[name]),torch.from_numpy(labels[name])),batch_size=128,shuffle=name=="train") for name in ("train","validation")}
            trainer=pl.Trainer(accelerator="gpu" if torch.cuda.is_available() else "cpu",devices=1,precision="16-mixed" if torch.cuda.is_available() else "32-true",max_epochs=75,callbacks=[checkpoint,pl.callbacks.EarlyStopping(monitor="val_loss",patience=10)],logger=pl.loggers.CSVLogger(str(directory),name="training"),log_every_n_steps=1)
            trainer.fit(OccurrenceModule(matrices["train"].shape[1]),loaders["train"],loaders["validation"])
            best_model_path=checkpoint.best_model_path
        model=OccurrenceModule.load_from_checkpoint(best_model_path,map_location="cpu",weights_only=True).eval()
        with torch.inference_mode():
            scores={name:torch.sigmoid(model(torch.from_numpy(matrices[name]))).numpy() for name in ("validation","test") if name in matrices}
        threshold=select_threshold(labels["validation"],scores["validation"])
        report["models"][ablation]={"validation":metrics(labels["validation"],scores["validation"],threshold),"test":metrics(labels["test"],scores["test"],threshold) if len(test) and test.label.nunique()==2 else None}
        report["models"][ablation]["checkpoint"]=Path(best_model_path).name
        report["models"][ablation]["checkpoint_sha256"]=hashlib.sha256(Path(best_model_path).read_bytes()).hexdigest()
        report["models"][ablation]["preprocessing_sha256"]=hashlib.sha256((directory / "preprocessing.joblib").read_bytes()).hexdigest()
        if "test" in scores:
            predictions[ablation]=scores["test"]
        if ablation=="combined":
            if arguments.evaluate_only:
                forest=joblib.load(directory / "random_forest.joblib")
            else:
                forest=RandomForestClassifier(n_estimators=300,min_samples_leaf=5,n_jobs=8,random_state=42)
                forest.fit(matrices["train"],labels["train"])
                joblib.dump(forest,directory / "random_forest.joblib")
            forest_validation=forest.predict_proba(matrices["validation"])[:,1]
            forest_threshold=select_threshold(labels["validation"],forest_validation)
            forest_test=forest.predict_proba(matrices["test"])[:,1] if len(test) else None
            report["models"]["random_forest"]={"validation":metrics(labels["validation"],forest_validation,forest_threshold),"test":metrics(labels["test"],forest_test,forest_threshold) if len(test) and test.label.nunique()==2 else None}
    if arguments.evaluate_only and (output / "test_predictions.csv").exists():
        previous=pd.read_csv(output / "test_predictions.csv")
        compared=predictions.merge(previous,on="sample_id",suffixes=("_recovered","_saved"),validate="one_to_one")
        if len(compared)!=len(predictions) or len(previous)!=len(predictions):
            raise ValueError("Saved prediction sample IDs do not match the recovered run.")
        for name in ("weather_only","hyperspectral_only","combined"):
            if not np.allclose(compared[name+"_recovered"],compared[name+"_saved"],rtol=0,atol=1e-6):
                raise ValueError(f"Recovered {name} scores disagree with the saved predictions.")
        print("Recovered scores match the saved pre-crash predictions.",flush=True)
    else:
        predictions.to_csv(output / "test_predictions.csv",index=False)
    report["cohort_sha256"]=hashlib.sha256((output / "model_cohort.csv").read_bytes()).hexdigest()
    serialized=json.dumps(report,indent=2,allow_nan=False)
    temporary=output / "evaluation.json.tmp"
    temporary.write_text(serialized,encoding="utf-8")
    temporary.replace(output / "evaluation.json")
    print(json.dumps({"training_complete":True,"operationally_ready":False,"support":gate["support"],"test_has_minimum_support":report["test_has_minimum_support"]},indent=2))


if __name__=="__main__":
    main()