"""Freeze the NOAA ISD station inventory before full thunder extraction."""
import hashlib,io,json
from pathlib import Path
import pandas as pd,requests
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/isd_thunder_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());root=ROOT/c['raw_root'];root.mkdir(parents=True,exist_ok=True);inventory=root/'isd-history.csv'
 if not inventory.exists():r=requests.get(c['source']['inventory_url'],timeout=180);r.raise_for_status();inventory.write_bytes(r.content)
 frame=pd.read_csv(inventory,dtype=str);selected=frame[frame.STATE.isin(c['states'])&(frame.BEGIN<='20180101')&(frame.END>='20231231')&frame.LAT.notna()&frame.LON.notna()].copy();selected['station']=selected.USAF+selected.WBAN;selected=selected.sort_values(['STATE','station']).drop_duplicates('station');columns=['station','USAF','WBAN','STATION NAME','CTRY','STATE','ICAO','LAT','LON','ELEV(M)','BEGIN','END'];selected[columns].to_csv(root/'station_cohort.csv',index=False);manifest={'version':c['experiment_id'],'inventory_sha256':sha256(inventory),'station_cohort_sha256':sha256(root/'station_cohort.csv'),'stations':len(selected),'states':selected.STATE.value_counts().sort_index().to_dict(),'years':c['source']['years'],'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(root/'station_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()