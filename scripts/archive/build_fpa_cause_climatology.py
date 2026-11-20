"""Build leakage-safe pre-2018 FPA-FOD cause climatology features."""
import hashlib,json,sqlite3
from pathlib import Path
import numpy as np,pandas as pd
from rasterio.warp import transform
from scipy.spatial import cKDTree
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/fpa_cause_climatology_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());source_c=json.loads((ROOT/c['source_config']).read_text());raw=ROOT/source_c['raw_root'];source_manifest=json.loads((raw/'source_manifest.json').read_text());db=raw/source_manifest['sqlite'];states=source_c['pilot_states'];placeholders=','.join('?'*len(states));start,end=c['history_years']
 with sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro',uri=True) as connection:fires=pd.read_sql_query(f"SELECT FOD_ID,FIRE_YEAR,DISCOVERY_DATE,NWCG_GENERAL_CAUSE,LATITUDE,LONGITUDE FROM Fires WHERE FIRE_YEAR BETWEEN ? AND ? AND STATE IN ({placeholders})",connection,params=[start,end,*states])
 fires['date']=pd.to_datetime(fires.DISCOVERY_DATE,errors='coerce');fires=fires.dropna(subset=['date','LATITUDE','LONGITUDE']);fires['month']=fires.date.dt.month;known=~fires.NWCG_GENERAL_CAUSE.isin(['Natural','Missing data/not specified/undetermined']);fires['category']=np.where(fires.NWCG_GENERAL_CAUSE.eq('Natural'),'natural_lightning_proxy',np.where(fires.NWCG_GENERAL_CAUSE.eq('Missing data/not specified/undetermined'),'unknown',np.where(known,'human','unknown')));x,y=transform('EPSG:4326','EPSG:6933',fires.LONGITUDE.tolist(),fires.LATITUDE.tolist());fires['x']=x;fires['y']=y;cells=pd.read_csv(ROOT/c['cell_source'],usecols=['cell_id','grid_x','grid_y']);points=cells[['grid_x','grid_y']].to_numpy(float);categories=list(c['categories']);nearest={}
 for category in categories:
  subset=fires.loc[fires.category.eq(category),['x','y']].to_numpy();tree=cKDTree(subset);nearest[category]=tree.query(points,k=1,workers=-1)[0]/1000
 parts=[];years=end-start+1
 for month in c['months']:
  result=pd.DataFrame({'cell_id':cells.cell_id,'month':month})
  for category in categories:
   subset=fires.loc[fires.category.eq(category)&fires.month.eq(month),['x','y']].to_numpy();tree=cKDTree(subset);result[f'fpa_{category}_nearest_history_km']=nearest[category]
   for radius in c['radii_km']:result[f'fpa_{category}_monthly_count_r{radius}km_per_year']=tree.query_ball_point(points,r=radius*1000,return_length=True,workers=-1)/years
  parts.append(result);print(f'FPA climatology month {month}: {len(result):,}',flush=True)
 output=pd.concat(parts,ignore_index=True);root=ROOT/c['processed_root'];root.mkdir(parents=True,exist_ok=True);path=root/'fpa_cause_climatology.csv.gz';output.to_csv(path,index=False,compression='gzip',float_format='%.8g');features=[x for x in output if x not in {'cell_id','month'}];manifest={'version':c['experiment_id'],'rows':len(output),'cells':len(cells),'history_years':c['history_years'],'source_records':len(fires),'features':features,'output_sha256':sha256(path),'database_sha256':sha256(db),'post_2017_fires_used':False,'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False};(root/'feature_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps({'rows':len(output),'source_records':len(fires),'features':len(features)}))
if __name__=='__main__':main()