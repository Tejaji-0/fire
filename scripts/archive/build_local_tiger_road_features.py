"""Rasterize frozen 2018 TIGER roads and derive cell-level access features."""
import hashlib,json
from pathlib import Path
import fiona,numpy as np,pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import transform_geom
from scipy.ndimage import distance_transform_edt,uniform_filter

ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/local_tiger_roads_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());raw=ROOT/c['raw_root'];source=json.loads((raw/'source_manifest.json').read_text());out=ROOT/c['processed_root'];out.mkdir(parents=True,exist_ok=True);cells=pd.read_csv(ROOT/c['cell_source'],usecols=['cell_id','grid_x','grid_y']);res=int(c['raster_resolution_m']);margin=max(c['density_radii_km'])*1000+res;left=np.floor((cells.grid_x.min()-margin)/res)*res;right=np.ceil((cells.grid_x.max()+margin)/res)*res;bottom=np.floor((cells.grid_y.min()-margin)/res)*res;top=np.ceil((cells.grid_y.max()+margin)/res)*res;width=int((right-left)/res);height=int((top-bottom)/res);affine=from_origin(left,top,res,res);all_geoms=[];primary_geoms=[];counts={'S1100':0,'S1200':0}
 for name,metadata in source['files'].items():
  with fiona.open('zip://'+str(raw/name)) as features:
   for feature in features:
    road_class=feature['properties']['MTFCC'];geometry=transform_geom(features.crs,'EPSG:6933',feature.geometry.__geo_interface__,precision=1);all_geoms.append(geometry);counts[road_class]=counts.get(road_class,0)+1
    if road_class=='S1100':primary_geoms.append(geometry)
 print(json.dumps({'road_features':len(all_geoms),'primary':len(primary_geoms),'raster':[height,width]}),flush=True);rows=np.floor((top-cells.grid_y.to_numpy())/res).astype(int).clip(0,height-1);cols=np.floor((cells.grid_x.to_numpy()-left)/res).astype(int).clip(0,width-1);result=cells.copy()
 for name,geometries in [('all',all_geoms),('primary',primary_geoms)]:
  mask=rasterize(((geometry,1) for geometry in geometries),out_shape=(height,width),transform=affine,fill=0,all_touched=True,dtype='uint8');distance=distance_transform_edt(mask==0,sampling=res);result[f'tiger_distance_{name}_road_m']=distance[rows,cols].astype(np.float32);del distance
  values=mask.astype(np.float32)
  for radius in c['density_radii_km']:
   size=2*int(radius*1000/res)+1;density=uniform_filter(values,size=size,mode='constant');result[f'tiger_{name}_road_pixel_fraction_r{radius}km']=density[rows,cols].astype(np.float32);del density
 output=out/'tiger_road_features.csv.gz';result.to_csv(output,index=False,compression='gzip',float_format='%.8g');features=[x for x in result if x not in {'cell_id','grid_x','grid_y'}];manifest={'version':c['version'],'source_manifest_sha256':sha256(raw/'source_manifest.json'),'rows':len(result),'features':features,'road_feature_counts':counts,'raster_resolution_m':res,'density_shape':'square_window_pixel_fraction','output_sha256':sha256(output),'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False,'current_road_snapshot_used':False};(out/'feature_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps({'rows':len(result),'features':features},indent=2))
if __name__=='__main__':main()