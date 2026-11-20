"""Link 2018-2020 positive-cohort WFIGS incidents to independent FPA-FOD records."""
from __future__ import annotations
import hashlib,json,re,sqlite3
from pathlib import Path
import numpy as np,pandas as pd
from rasterio.warp import transform
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/fpa_fod_pilot_v1.json'
def sha256(path):
 d=hashlib.sha256()
 with path.open('rb') as s:
  for block in iter(lambda:s.read(1024*1024),b''):d.update(block)
 return d.hexdigest()
def normalized(value):return re.sub(r'[^A-Z0-9]','',str(value or '').upper())
def main():
 c=json.loads(CONFIG.read_text());raw=ROOT/c['raw_root'];manifest=json.loads((raw/'source_manifest.json').read_text());db=raw/manifest['sqlite'];out=ROOT/c['artifact_root'];out.mkdir(parents=True,exist_ok=True)
 ids=set()
 for year in c['pilot_years']:
  cohort=pd.read_csv(ROOT/f'data/processed/local_history_v1/cohort_{year}.csv',usecols=['label','outcome_incident_ids'])
  ids.update(x for text in cohort.loc[cohort.label.eq(1),'outcome_incident_ids'] for x in str(text).split('|') if x)
 source={}
 for year in c['pilot_years']:
  with (ROOT/f'data/raw/dataset_v2/development/{year}.jsonl').open(encoding='utf-8') as stream:
   for line in stream:
    row=json.loads(line);identifier=str(row.get('UniqueFireIdentifier') or '')
    if identifier in ids and identifier not in source:source[identifier]=row
 fields=['FOD_ID','FPA_ID','LOCAL_FIRE_REPORT_ID','LOCAL_INCIDENT_ID','ICS_209_PLUS_INCIDENT_JOIN_ID','MTBS_ID','FIRE_YEAR','DISCOVERY_DATE','DISCOVERY_TIME','NWCG_CAUSE_CLASSIFICATION','NWCG_GENERAL_CAUSE','FIRE_SIZE','LATITUDE','LONGITUDE','STATE']
 placeholders=','.join('?'*len(c['pilot_states']));query=f"SELECT {','.join(fields)} FROM Fires WHERE FIRE_YEAR BETWEEN 2018 AND 2020 AND STATE IN ({placeholders})"
 with sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro',uri=True) as connection:fpa=pd.read_sql_query(query,connection,params=c['pilot_states'])
 fpa['date']=pd.to_datetime(fpa.DISCOVERY_DATE,errors='coerce');fx,fy=transform('EPSG:4326','EPSG:6933',fpa.LONGITUDE.tolist(),fpa.LATITUDE.tolist());fpa['x']=fx;fpa['y']=fy;daily={day:(group,cKDTree(group[['x','y']].to_numpy())) for day,group in fpa.groupby(fpa.date.dt.date)};rows=[]
 id_fields=['FPA_ID','LOCAL_FIRE_REPORT_ID','LOCAL_INCIDENT_ID','ICS_209_PLUS_INCIDENT_JOIN_ID','MTBS_ID']
 for identifier in sorted(ids):
  w=source[identifier];date=pd.Timestamp(w['discovery_utc']).date();wx,wy=transform('EPSG:4326','EPSG:6933',[w['longitude']],[w['latitude']]);candidates=[]
  for offset in (-1,0,1):
   item=daily.get(date+pd.Timedelta(days=offset))
   if not item:continue
   group,tree=item
   for index in tree.query_ball_point([wx[0],wy[0]],r=5000):
    candidate=group.iloc[index].to_dict();candidate['distance_m']=float(np.hypot(candidate['x']-wx[0],candidate['y']-wy[0]));candidate['date_offset_days']=offset;candidate['identifier_exact']=any(normalized(candidate[field])==normalized(identifier) for field in id_fields);candidates.append(candidate)
  candidates.sort(key=lambda x:(not x['identifier_exact'],abs(x['date_offset_days']),x['distance_m']));best=candidates[0] if candidates else None;same_day_close=[x for x in candidates if x['date_offset_days']==0 and x['distance_m']<=1609.344]
  if not best:classification='no_fpa_candidate_within_5km_plusminus1d'
  elif best['identifier_exact']:classification='exact_identifier_corroboration'
  elif len(same_day_close)==1:classification='unique_same_day_within_1mile'
  else:classification='ambiguous_spatiotemporal_candidate'
  w_cause=str(w.get('FireCauseGeneral') or '');f_cause=str(best.get('NWCG_GENERAL_CAUSE') or '') if best else ''
  rows.append({'wfigs_incident_id':identifier,'wfigs_discovery_utc':w['discovery_utc'],'wfigs_longitude':w['longitude'],'wfigs_latitude':w['latitude'],'wfigs_cause_general':w_cause,'candidate_count_5km_plusminus1d':len(candidates),'link_classification':classification,'fpa_fod_id':best.get('FOD_ID') if best else None,'fpa_discovery_date':best.get('DISCOVERY_DATE') if best else None,'fpa_discovery_time_local_unknown_timezone':best.get('DISCOVERY_TIME') if best else None,'fpa_longitude':best.get('LONGITUDE') if best else None,'fpa_latitude':best.get('LATITUDE') if best else None,'fpa_general_cause':f_cause,'distance_m':best.get('distance_m') if best else None,'date_offset_days':best.get('date_offset_days') if best else None,'cause_lightning_agreement':bool(best and 'LIGHTNING' in w_cause.upper() and f_cause.upper() in {'NATURAL','LIGHTNING'}),'physical_ignition_verified':False})
 result=pd.DataFrame(rows);result.to_csv(out/'wfigs_fpa_fod_linkage_2018_2020.csv',index=False,float_format='%.8g');counts=result.link_classification.value_counts().to_dict();supported=result.link_classification.ne('no_fpa_candidate_within_5km_plusminus1d')
 summary={'status':'complete_independent_incident_source_pilot','wfigs_positive_incidents':len(result),'fpa_candidate_records':len(fpa),'classification_counts':counts,'any_candidate_count':int(supported.sum()),'any_candidate_fraction':float(supported.mean()),'exact_identifier_count':int(result.link_classification.eq('exact_identifier_corroboration').sum()),'unique_same_day_one_mile_count':int(result.link_classification.eq('unique_same_day_within_1mile').sum()),'ambiguous_candidate_count':int(result.link_classification.eq('ambiguous_spatiotemporal_candidate').sum()),'no_candidate_count':int((~supported).sum()),'wfigs_lightning_incidents':int(result.wfigs_cause_general.str.contains('Lightning',case=False,na=False).sum()),'lightning_cause_agreement_count':int(result.cause_lightning_agreement.sum()),'discovery_time_interpretation':'FPA-FOD discovery time is local reporting time with no uniform timezone field; it is not converted to UTC or called ignition.','target_changed':False,'rows_relabelled':0,'predictor_created':False,'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False,'database_sha256':sha256(db)}
 (out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()