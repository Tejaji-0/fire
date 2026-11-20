"""Stream and aggregate a frozen pre-issue GOES-18 GLM compatibility pilot."""
from __future__ import annotations
import hashlib,json,re,time,xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np,pandas as pd,requests
from netCDF4 import Dataset
from rasterio.warp import transform
from scipy.spatial import cKDTree
from sklearn.metrics import average_precision_score

ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/goes_glm_pilot_v1.json';START=re.compile(r'_s(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})')
def key_time(key):
 m=START.search(key);year,day,hour,minute,second=map(int,m.groups());return datetime(year,1,1,tzinfo=timezone.utc)+timedelta(days=day-1,hours=hour,minutes=minute,seconds=second)
def list_hour(base,prefix):
 r=requests.get(base,params={'list-type':'2','prefix':prefix,'max-keys':'1000'},timeout=60);r.raise_for_status();root=ET.fromstring(r.content);ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
 return [(x.find('s:Key',ns).text,int(x.find('s:Size',ns).text),x.find('s:ETag',ns).text.strip('"')) for x in root.findall('s:Contents',ns)]
def get_bytes(url):
 for attempt in range(4):
  try:r=requests.get(url,timeout=90);r.raise_for_status();return r.content
  except requests.RequestException:
   if attempt==3:raise
   time.sleep(2**attempt)
def parse(content,key):
 d=Dataset('memory.nc',memory=content);rows=[]
 try:
  if 'number_of_flashes' not in d.dimensions:return rows
  lat=np.asarray(d['flash_lat'][:]);lon=np.asarray(d['flash_lon'][:]);quality=np.asarray(d['flash_quality_flag'][:]);offset=np.asarray(d['flash_time_offset_of_first_event'][:],dtype=float);units=d['flash_time_offset_of_first_event'].units;base=datetime.fromisoformat(units.split('since ')[1]).replace(tzinfo=timezone.utc)
  energy=np.asarray(d['flash_energy'][:],dtype=float);area=np.asarray(d['flash_area'][:],dtype=float)
  for i in np.flatnonzero((quality==0)&(lon>=-125)&(lon<=-100)&(lat>=30)&(lat<=50)):rows.append({'source_key':key,'flash_time_utc':(base+timedelta(seconds=float(offset[i]))).isoformat(),'latitude':float(lat[i]),'longitude':float(lon[i]),'energy_j':float(energy[i]),'area_m2':float(area[i])})
 finally:d.close()
 return rows
def main():
 c=json.loads(CONFIG.read_text());out=ROOT/c['output_root'];out.mkdir(parents=True,exist_ok=True);base=c['source']['bucket_url'];objects={};flashes=[]
 for text in c['pilot_dates']:
  issue=datetime.fromisoformat(text).replace(tzinfo=timezone.utc);start=issue-timedelta(minutes=c['lookback_minutes']);hour=start;prefix=f"{c['source']['product']}/{hour.year}/{hour.timetuple().tm_yday:03d}/{hour.hour:02d}/";listed=list_hour(base,prefix);selected=[item for item in listed if start<=key_time(item[0])<issue]
  if len(selected)<40:raise ValueError(f'Incomplete GLM cadence for {text}: {len(selected)} files')
  with ThreadPoolExecutor(max_workers=8) as pool:contents=list(pool.map(lambda item:get_bytes(base+'/'+item[0]),selected))
  for (key,size,etag),content in zip(selected,contents):
   if len(content)!=size:raise ValueError(f'Size mismatch {key}')
   objects[key]={'bytes':size,'etag':etag,'sha256':hashlib.sha256(content).hexdigest()};flashes.extend(parse(content,key))
  print(f'GLM {text}: {len(selected)} files, cumulative flashes {len(flashes):,}',flush=True)
 flash=pd.DataFrame(flashes);flash.to_csv(out/'western_flashes.csv.gz',index=False,compression='gzip');cohort=pd.read_csv(ROOT/c['cohort'],low_memory=False);cohort=cohort.loc[cohort.issue_date.isin(c['pilot_dates'])].copy();features=[]
 for text,rows in cohort.groupby('issue_date',sort=True):
  subset=flash.loc[pd.to_datetime(flash.flash_time_utc,utc=True).dt.date==pd.Timestamp(text).date()-timedelta(days=1)].copy() if len(flash) else flash.copy();cx,cy=transform('EPSG:4326','EPSG:6933',rows.longitude.tolist(),rows.latitude.tolist());record=rows[['sample_id','issue_date','label','state','spatial_block100km','outcome_incident_ids']].copy()
  if len(subset):
   fx,fy=transform('EPSG:4326','EPSG:6933',subset.longitude.tolist(),subset.latitude.tolist());tree=cKDTree(np.column_stack([fx,fy]));points=np.column_stack([cx,cy]);distance,_=tree.query(points,k=1);record['glm_nearest_flash_km']=distance/1000
   for radius in c['radii_km']:record[f'glm_flash_count_r{radius}km_15m']=[len(x) for x in tree.query_ball_point(points,r=radius*1000)]
  else:
   record['glm_nearest_flash_km']=np.nan
   for radius in c['radii_km']:record[f'glm_flash_count_r{radius}km_15m']=0
  features.append(record)
 opportunities=pd.concat(features,ignore_index=True);opportunities.to_csv(out/'pilot_opportunity_features.csv.gz',index=False,compression='gzip');metrics={}
 for radius in c['radii_km']:
  scores=opportunities[f'glm_flash_count_r{radius}km_15m'].to_numpy();metrics[f'r{radius}km']={'average_precision_diagnostic':float(average_precision_score(opportunities.label,scores)),'positive_nonzero_fraction':float((scores[opportunities.label.eq(1)]>0).mean()),'negative_nonzero_fraction':float((scores[opportunities.label.eq(0)]>0).mean())}
 manifest={'objects':objects,'object_count':len(objects),'bytes_streamed':sum(x['bytes'] for x in objects.values()),'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(out/'source_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');summary={'status':'complete_source_compatibility_pilot','dates':len(c['pilot_dates']),'opportunity_rows':len(opportunities),'positives':int(opportunities.label.sum()),'prevalence_outcome_stratified':float(opportunities.label.mean()),'western_flashes':len(flash),'metrics':metrics,'performance_claim_allowed':False,'issue_time_convention':c['issue_time_convention'],'lookback_minutes':c['lookback_minutes'],'next_decision':'Expand only if timing coverage is complete and lightning incidence differs enough to justify a preregistered natural-population experiment.','acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()