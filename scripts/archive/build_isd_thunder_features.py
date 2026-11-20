"""Build pre-issue multi-day ISD thunder and station-coverage features."""
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from rasterio.warp import transform
from scipy.spatial import cKDTree
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/isd_thunder_v1.json';COHORT=ROOT/'data/processed/local_weather_power_v1'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());processed=ROOT/c['processed_root'];source=json.loads((processed/'source_manifest.json').read_text());events=pd.read_csv(processed/'thunder_reports.csv.gz',low_memory=False);events['time']=pd.to_datetime(events.DATE,utc=True);ex,ey=transform('EPSG:4326','EPSG:6933',events.LONGITUDE.tolist(),events.LATITUDE.tolist());events['x']=ex;events['y']=ey;coverage=pd.read_csv(processed/'station_year_coverage.csv.gz',dtype={'station':str},low_memory=False);stations=pd.read_csv(ROOT/c['raw_root']/'station_cohort.csv',dtype={'station':str});coverage=coverage.merge(stations[['station','LAT','LON']],on='station',how='left',validate='many_to_one');out=processed/'features';out.mkdir(parents=True,exist_ok=True);outputs={};feature_names=[]
 for year in c['source']['years']:
  frame=pd.read_csv(COHORT/f'cohort_weather_{year}.csv.gz',usecols=['sample_id','longitude','latitude','issue_date']);cx,cy=transform('EPSG:4326','EPSG:6933',frame.longitude.tolist(),frame.latitude.tolist());frame['x']=cx;frame['y']=cy;result=frame[['sample_id']].copy();year_events=events.loc[events.time.dt.year.between(year-1,year)].copy();year_coverage=coverage.loc[coverage.year.eq(year)&coverage.available.eq(True)&coverage.weather_code_rows.gt(0)].dropna(subset=['LAT','LON']);sx,sy=transform('EPSG:4326','EPSG:6933',year_coverage.LON.astype(float).tolist(),year_coverage.LAT.astype(float).tolist());station_tree=cKDTree(np.column_stack([sx,sy]));points=frame[['x','y']].to_numpy();nearest=station_tree.query(points,k=1,workers=-1)[0]/1000;result['isd_nearest_reporting_station_km']=nearest
  for radius in (100,200):result[f'isd_reporting_station_count_r{radius}km']=station_tree.query_ball_point(points,r=radius*1000,return_length=True,workers=-1)
  issue_series=pd.to_datetime(frame.issue_date,utc=True);groups=issue_series.groupby(issue_series).groups
  for window in c['lookback_days']:
   for radius in c['radii_km']:result[f'isd_thunder_count_r{radius}km_{window}d']=0
  result['isd_nearest_thunder_km_7d']=np.nan;result['isd_hours_since_thunder_r200km_7d']=np.nan
  for issue,indices in groups.items():
   idx=np.asarray(list(indices),dtype=int);point_subset=points[idx]
   for window in c['lookback_days']:
    subset=year_events.loc[(year_events.time>=issue-pd.Timedelta(days=window))&(year_events.time<issue)]
    if subset.empty:continue
    tree=cKDTree(subset[['x','y']].to_numpy())
    for radius in c['radii_km']:result.loc[idx,f'isd_thunder_count_r{radius}km_{window}d']=tree.query_ball_point(point_subset,r=radius*1000,return_length=True)
    if window==7:
     distance,nearest_index=tree.query(point_subset,k=1);result.loc[idx,'isd_nearest_thunder_km_7d']=distance/1000;neighbors=tree.query_ball_point(point_subset,r=200000)
   times=subset.time.astype('int64').to_numpy();result.loc[idx,'isd_hours_since_thunder_r200km_7d']=[float((issue.value-times[np.asarray(items,dtype=int)].max())/3.6e12) if items else np.nan for items in neighbors]
  path=out/f'isd_thunder_features_{year}.csv.gz';result.to_csv(path,index=False,compression='gzip',float_format='%.8g');feature_names=[x for x in result if x!='sample_id'];outputs[str(year)]={'rows':len(result),'sha256':sha256(path),'reporting_stations':len(year_coverage),'thunder_reports':int((events.time.dt.year==year).sum())};print(year,outputs[str(year)],flush=True)
 manifest={'version':c['experiment_id'],'source_manifest_sha256':sha256(processed/'source_manifest.json'),'years':outputs,'features':feature_names,'issue_time_convention':'00:00 UTC at start of issue_date','strictly_pre_issue':True,'no_report_not_treated_as_verified_no_lightning':True,'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(processed/'feature_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps({'complete':True,'features':feature_names},indent=2))
if __name__=='__main__':main()