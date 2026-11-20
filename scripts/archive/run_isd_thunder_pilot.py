"""Assess ISD present-weather thunder-code support on a frozen 22-station pilot."""
import hashlib,json,io
from pathlib import Path
import pandas as pd,requests
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/isd_thunder_pilot_v1.json'
def code(value):
 try:return int(str(value).split(',')[0])
 except (ValueError,TypeError):return None
def main():
 c=json.loads(CONFIG.read_text());out=ROOT/c['output_root'];out.mkdir(parents=True,exist_ok=True);rows=[];files={};thunder=set(c['source']['thunder_codes']);columns=['STATION','DATE','LATITUDE','LONGITUDE','NAME','REPORT_TYPE',*c['source']['weather_columns']]
 for station in c['stations']:
  url=f"{c['source']['base_url']}/{c['source']['year']}/{station}.csv";r=requests.get(url,timeout=180)
  if r.status_code==404:files[station]={'url':url,'available':False};print(station,'missing',flush=True);continue
  r.raise_for_status();content=r.content;files[station]={'url':url,'available':True,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()};frame=pd.read_csv(io.BytesIO(content),usecols=lambda x:x in columns,low_memory=False)
  for name in c['source']['weather_columns']:
   if name not in frame:frame[name]=pd.NA
  parsed=frame[c['source']['weather_columns']].apply(lambda column:column.map(code));available=parsed.notna().any(axis=1);is_thunder=parsed.isin(thunder).any(axis=1);selected=frame.loc[is_thunder,['STATION','DATE','LATITUDE','LONGITUDE','NAME','REPORT_TYPE']].copy();selected['weather_codes']=['|'.join(str(int(x)) for x in parsed.loc[index].dropna()) for index in selected.index];rows.append(selected);files[station].update({'rows':len(frame),'weather_code_rows':int(available.sum()),'thunder_rows':int(is_thunder.sum())});print(station,len(frame),int(available.sum()),int(is_thunder.sum()),flush=True)
 events=pd.concat(rows,ignore_index=True) if rows else pd.DataFrame();events.to_csv(out/'thunder_reports_2023.csv',index=False);available=[x for x in files.values() if x.get('available')];summary={'status':'complete_source_compatibility_pilot','stations_requested':len(c['stations']),'stations_downloaded':len(available),'missing_station_files':len(c['stations'])-len(available),'bytes':sum(x['bytes'] for x in available),'observation_rows':sum(x['rows'] for x in available),'weather_code_rows':sum(x['weather_code_rows'] for x in available),'thunder_report_rows':len(events),'stations_with_thunder':int(events.STATION.nunique()) if len(events) else 0,'thunder_dates':int(pd.to_datetime(events.DATE).dt.date.nunique()) if len(events) else 0,'interpretation':c['interpretation'],'performance_claim_allowed':False,'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(out/'source_manifest.json').write_text(json.dumps({'files':files},indent=2,sort_keys=True)+'\n');(out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()