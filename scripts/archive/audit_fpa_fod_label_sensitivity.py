"""Audit WFIGS labels against independent FPA-FOD occurrences without relabeling training data."""
from __future__ import annotations
import json,sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path
import numpy as np,pandas as pd
from rasterio.warp import transform
from sklearn.metrics import average_precision_score,confusion_matrix

ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/fpa_fod_pilot_v1.json'
def metrics(labels,scores,predicted):
 tn,fp,fn,tp=confusion_matrix(labels,predicted,labels=[0,1]).ravel();return {'rows':len(labels),'positives':int(labels.sum()),'prevalence':float(labels.mean()),'tn':int(tn),'fp':int(fp),'fn':int(fn),'tp':int(tp),'precision':float(tp/(tp+fp)) if tp+fp else 0.0,'recall':float(tp/(tp+fn)) if tp+fn else 0.0,'average_precision':float(average_precision_score(labels,scores))}
def main():
 c=json.loads(CONFIG.read_text());raw=ROOT/c['raw_root'];manifest=json.loads((raw/'source_manifest.json').read_text());db=raw/manifest['sqlite'];out=ROOT/c['artifact_root'];out.mkdir(parents=True,exist_ok=True);states=c['pilot_states'];placeholders=','.join('?'*len(states))
 with sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro',uri=True) as connection:fpa=pd.read_sql_query(f"SELECT FOD_ID,DISCOVERY_DATE,LATITUDE,LONGITUDE FROM Fires WHERE FIRE_YEAR BETWEEN 2018 AND 2020 AND STATE IN ({placeholders})",connection,params=states)
 fpa['date']=pd.to_datetime(fpa.DISCOVERY_DATE,errors='coerce');fpa=fpa.dropna(subset=['date','LATITUDE','LONGITUDE']);x,y=transform('EPSG:4326','EPSG:6933',fpa.LONGITUDE.tolist(),fpa.LATITUDE.tolist());fpa['cell_x']=np.floor(np.asarray(x)/5000).astype(int);fpa['cell_y']=np.floor(np.asarray(y)/5000).astype(int);fpa['ordinal']=fpa.date.map(lambda value:value.date().toordinal());index=defaultdict(list)
 for row in fpa.itertuples(index=False):index[(int(row.cell_x),int(row.cell_y),int(row.ordinal))].append(str(row.FOD_ID))
 outputs=[]
 for year in c['pilot_years']:
  cohort=pd.read_csv(ROOT/f'data/processed/local_history_v1/cohort_{year}.csv',usecols=['sample_id','year','cell_x','cell_y','issue_date','label','outcome_incident_ids']);records=[]
  for row in cohort.itertuples(index=False):
   issue=date.fromisoformat(str(row.issue_date)[:10]).toordinal();exact=[];buffered=[]
   for day in range(issue,issue+7):
    exact.extend(index.get((int(row.cell_x),int(row.cell_y),day),[]))
    for dx in (-1,0,1):
     for dy in (-1,0,1):buffered.extend(index.get((int(row.cell_x)+dx,int(row.cell_y)+dy,day),[]))
   records.append({'sample_id':row.sample_id,'year':year,'issue_date':row.issue_date,'wfigs_label':int(row.label),'wfigs_incident_ids':row.outcome_incident_ids if pd.notna(row.outcome_incident_ids) else '','fpa_exact_label':int(bool(exact)),'fpa_exact_ids':'|'.join(sorted(set(exact))),'fpa_buffered_label':int(bool(buffered)),'fpa_buffered_ids':'|'.join(sorted(set(buffered)))})
  outputs.append(pd.DataFrame(records));print(f'FPA label audit {year}: {len(records):,}',flush=True)
 rows=pd.concat(outputs,ignore_index=True);rows['union_exact_label']=rows[['wfigs_label','fpa_exact_label']].max(axis=1);rows.to_csv(out/'fpa_label_sensitivity_2018_2020.csv.gz',index=False,compression='gzip');cross=pd.crosstab(rows.wfigs_label,rows.fpa_exact_label).reindex(index=[0,1],columns=[0,1],fill_value=0)
 predictions=pd.read_csv(ROOT/'artifacts/local_modis_augmentation_v1/selected_rolling_oof_predictions.csv.gz');p2020=predictions.loc[predictions.year.eq(2020),['sample_id','score','predicted']].merge(rows.loc[rows.year.eq(2020)],on='sample_id',validate='one_to_one');reports={name:metrics(p2020[column].to_numpy(int),p2020.score.to_numpy(float),p2020.predicted.to_numpy(bool)) for name,column in [('wfigs','wfigs_label'),('fpa_exact','fpa_exact_label'),('union_exact','union_exact_label'),('fpa_buffered','fpa_buffered_label')]};wfp=(p2020.wfigs_label.eq(0)&p2020.predicted);explained=int((wfp&p2020.fpa_exact_label.eq(1)).sum())
 summary={'status':'complete_independent_label_sensitivity','full_rows_2018_2020':len(rows),'cross_tab_wfigs_rows_fpa_columns':cross.to_dict(),'fpa_exact_positive_rows':int(rows.fpa_exact_label.sum()),'wfigs_positive_rows':int(rows.wfigs_label.sum()),'union_exact_positive_rows':int(rows.union_exact_label.sum()),'wfigs_negative_fpa_exact_positive_rows':int((rows.wfigs_label.eq(0)&rows.fpa_exact_label.eq(1)).sum()),'wfigs_positive_fpa_exact_negative_rows':int((rows.wfigs_label.eq(1)&rows.fpa_exact_label.eq(0)).sum()),'oof_2020_reports_frozen_predictions':reports,'wfigs_false_positives_explained_by_fpa_exact':explained,'wfigs_2020_false_positives':int(wfp.sum()),'threshold_or_model_changed':False,'labels_rewritten':False,'target_changed':False,'interpretation':'Independent registry sensitivity only. FPA absence is not verified negative; point/date uncertainty and differing reporting coverage remain.','acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(out/'label_sensitivity_summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()