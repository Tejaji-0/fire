"""Pilot date/time and spatial compatibility of 2023 WFIGS positives with FIRMS."""
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from rasterio.warp import transform
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/local_ignition_source_pilot_v1'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 OUT.mkdir(parents=True,exist_ok=True);cohort=pd.read_csv(ROOT/'data/processed/local_history_v1/cohort_2023.csv',low_memory=False);ids={x for text in cohort.loc[cohort.label.eq(1),'outcome_incident_ids'] for x in str(text).split('|') if x}
 source={}
 with (ROOT/'data/raw/dataset_v2/development/2023.jsonl').open(encoding='utf-8') as f:
  for line in f:
   r=json.loads(line);identifier=str(r.get('UniqueFireIdentifier') or '')
   if identifier in ids and identifier not in source:source[identifier]=r
 firms_path=ROOT/'data/raw/firms/viirs-snpp_2023_all_countries/viirs-snpp/2023/viirs-snpp_2023_United_States.csv';firms=pd.read_csv(firms_path,dtype={'acq_time':str},low_memory=False);firms=firms.loc[firms.type.eq(0)&firms.confidence.isin(['n','h'])].copy();firms['acq_time']=firms.acq_time.str.zfill(4);firms['detected_utc']=pd.to_datetime(firms.acq_date.astype(str)+' '+firms.acq_time.str[:2]+':'+firms.acq_time.str[2:],utc=True);fx,fy=transform('EPSG:4326','EPSG:6933',firms.longitude.tolist(),firms.latitude.tolist());firms['x']=fx;firms['y']=fy
 daily={day:(group,cKDTree(group[['x','y']].to_numpy())) for day,group in firms.groupby(firms.detected_utc.dt.date)};rows=[]
 for identifier in sorted(ids):
  r=source.get(identifier);discovery=pd.Timestamp(r['discovery_utc']);x,y=transform('EPSG:4326','EPSG:6933',[r['longitude']],[r['latitude']]);matches=[]
  for day in pd.date_range(discovery.floor('D')-pd.Timedelta(days=2),discovery.floor('D')+pd.Timedelta(days=7),freq='D'):
   item=daily.get(day.date())
   if item:
    group,tree=item;indices=tree.query_ball_point([x[0],y[0]],r=5000);matches.extend(group.iloc[indices].to_dict('records'))
  matches.sort(key=lambda z:z['detected_utc']);first=matches[0] if matches else None;offset=(first['detected_utc']-discovery).total_seconds()/3600 if first else None
  rows.append({'incident_id':identifier,'wfigs_discovery_utc':discovery.isoformat(),'longitude':r['longitude'],'latitude':r['latitude'],'cause_general':r.get('FireCauseGeneral'),'cause_specific':r.get('FireCauseSpecific'),'firms_match_within_5km_minus2_plus7d':bool(first),'first_firms_detection_utc':first['detected_utc'].isoformat() if first else '', 'firms_minus_wfigs_hours':offset,'firms_before_wfigs':bool(first and offset<0),'match_count':len(matches)})
 result=pd.DataFrame(rows);result.to_csv(OUT/'wfigs_firms_2023_linkage.csv',index=False);matched=result.firms_match_within_5km_minus2_plus7d
 summary={'status':'complete_development_source_pilot','wfigs_incidents':len(result),'source_linked':len(source),'firms_matched':int(matched.sum()),'firms_match_fraction':float(matched.mean()),'firms_before_wfigs':int(result.firms_before_wfigs.sum()),'median_offset_hours':float(result.loc[matched,'firms_minus_wfigs_hours'].median()),'target_conclusion':'FIRMS corroborates satellite-observed heat, not physical ignition; WFIGS discovery and first FIRMS detection can precede either other.','wfigs_source_sha256':sha256(ROOT/'data/raw/dataset_v2/development/2023.jsonl'),'firms_source_sha256':sha256(firms_path),'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False}
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()