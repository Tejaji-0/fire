"""Stream, parse, hash, and checkpoint 2018-2023 ISD thunder reports."""
import gzip,hashlib,io,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd,requests
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/isd_thunder_v1.json'
def code(value):
 try:return int(str(value).split(',')[0])
 except (ValueError,TypeError):return None
def fetch(task,c,root):
 year,station=task;checkpoint=root/'checkpoints'/str(year)/f'{station}.json.gz'
 if checkpoint.exists():
  with gzip.open(checkpoint,'rt',encoding='utf-8') as stream:return json.load(stream)
 url=f"{c['source']['base_url']}/{year}/{station}.csv";r=requests.get(url,timeout=240)
 if r.status_code==404:result={'year':year,'station':station,'available':False,'url':url,'events':[]}
 else:
  r.raise_for_status();content=r.content;wanted=['STATION','DATE','LATITUDE','LONGITUDE','NAME','REPORT_TYPE',*c['source']['weather_columns']];frame=pd.read_csv(io.BytesIO(content),usecols=lambda x:x in wanted,low_memory=False)
  for name in c['source']['weather_columns']:
   if name not in frame:frame[name]=pd.NA
  parsed=frame[c['source']['weather_columns']].apply(lambda column:column.map(code));available=parsed.notna().any(axis=1);mask=parsed.isin(set(c['source']['thunder_codes'])).any(axis=1);events=frame.loc[mask,['STATION','DATE','LATITUDE','LONGITUDE','NAME','REPORT_TYPE']].to_dict('records');result={'year':year,'station':station,'available':True,'url':url,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),'rows':len(frame),'weather_code_rows':int(available.sum()),'thunder_rows':int(mask.sum()),'events':events}
 checkpoint.parent.mkdir(parents=True,exist_ok=True)
 with gzip.open(checkpoint,'wt',encoding='utf-8') as stream:json.dump(result,stream,separators=(',',':'))
 return result
def main():
 c=json.loads(CONFIG.read_text());raw=ROOT/c['raw_root'];stations=pd.read_csv(raw/'station_cohort.csv',dtype={'station':str}).station.tolist();tasks=[(year,station) for year in c['source']['years'] for station in stations];results=[]
 with ThreadPoolExecutor(max_workers=8) as pool:
  for index,result in enumerate(pool.map(lambda task:fetch(task,c,raw),tasks),1):results.append(result);print(f'ISD {index:,}/{len(tasks):,}',flush=True) if index%100==0 or index==len(tasks) else None
 events=[event|{'source_year':result['year']} for result in results for event in result['events']];processed=ROOT/c['processed_root'];processed.mkdir(parents=True,exist_ok=True);pd.DataFrame(events).to_csv(processed/'thunder_reports.csv.gz',index=False,compression='gzip');coverage=pd.DataFrame([{k:v for k,v in result.items() if k!='events'} for result in results]);coverage.to_csv(processed/'station_year_coverage.csv.gz',index=False,compression='gzip');available=coverage.available.eq(True);manifest={'version':c['experiment_id'],'station_manifest_sha256':hashlib.sha256((raw/'station_manifest.json').read_bytes()).hexdigest(),'station_years_requested':len(results),'station_years_available':int(available.sum()),'missing_station_years':int((~available).sum()),'bytes_streamed':int(coverage.loc[available,'bytes'].sum()),'observation_rows':int(coverage.loc[available,'rows'].sum()),'weather_code_rows':int(coverage.loc[available,'weather_code_rows'].sum()),'thunder_reports':len(events),'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(processed/'source_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()