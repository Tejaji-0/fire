"""Download and hash the frozen 2018 TIGER primary/secondary road archives."""
import hashlib,json
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/local_tiger_roads_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());root=ROOT/c['raw_root'];root.mkdir(parents=True,exist_ok=True);files={}
 for state,fips in c['source']['state_fips'].items():
  name=f'tl_2018_{fips}_prisecroads.zip';url=f"{c['source']['base_url']}/{name}";path=root/name
  if not path.exists():
   with requests.get(url,stream=True,timeout=180) as r:
    r.raise_for_status()
    with path.open('wb') as out:
     for block in r.iter_content(1024*1024):
      if block:out.write(block)
  files[name]={'state':state,'bytes':path.stat().st_size,'sha256':sha256(path),'url':url}
 manifest={'version':c['version'],'files':files,'bytes':sum(x['bytes'] for x in files.values()),'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False,'current_road_snapshot_used':False};(root/'source_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps({'files':len(files),'bytes':manifest['bytes']}))
if __name__=='__main__':main()