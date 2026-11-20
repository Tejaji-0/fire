"""Run a bounded rolling temporal ISD thunder-proxy ablation."""
import hashlib,json
from pathlib import Path
import joblib,numpy as np,pandas as pd
from scripts.run_local_terrain_augmentation import assess,make_model
ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/isd_thunder_augmentation_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n')
def main():
 c=json.loads(CONFIG.read_text());source_c=json.loads((ROOT/c['cause_config']).read_text());out=ROOT/c['artifact_root'];out.mkdir(parents=True,exist_ok=True)
 if (out/'evaluation.json').exists():raise ValueError('Thunder augmentation already exists')
 thunder_manifest=json.loads((ROOT/c['thunder_manifest']).read_text());thunder_cols=thunder_manifest['features'];base_eval=json.loads((ROOT/c['cause_evaluation']).read_text());base_features=base_eval['selection']['candidate_reports']['weather_modis_roads_cause_hgb']['features'];cause_manifest=json.loads((ROOT/source_c['cause_manifest']).read_text());cause=pd.read_csv(ROOT/source_c['cause_features']);roads=pd.read_csv(ROOT/source_c['road_features']);road_cols=[x for x in roads if x not in {'cell_id','grid_x','grid_y'}];years={}
 for year in range(2018,2024):
  frame=pd.read_csv(ROOT/source_c['weather_cohort_root']/f'cohort_weather_{year}.csv.gz',low_memory=False);frame['month']=pd.to_datetime(frame.issue_date).dt.month;modis=pd.read_csv(ROOT/source_c['modis_root']/f'modis_vi_features_{year}.csv.gz',low_memory=False);quality=modis.pop('modis_quality').fillna(65535).to_numpy(dtype=np.int64);modis['modis_modland_qa']=quality&3;modis['modis_usefulness']=(quality>>2)&15;modis['modis_aerosol']=(quality>>6)&3;modis['modis_adjacent_cloud']=(quality>>8)&1;modis['modis_mixed_cloud']=(quality>>10)&1;modis['modis_land_water']=(quality>>11)&7;modis['modis_snow']=(quality>>14)&1;modis['modis_shadow']=(quality>>15)&1;thunder=pd.read_csv(ROOT/c['thunder_root']/f'isd_thunder_features_{year}.csv.gz');frame=frame.merge(modis,on='sample_id',validate='one_to_one').merge(roads[['cell_id',*road_cols]],on='cell_id',validate='many_to_one').merge(cause,on=['cell_id','month'],validate='many_to_one').merge(thunder,on='sample_id',validate='one_to_one');years[year]=frame
 context=['longitude','latitude','day_of_year_sin','day_of_year_cos','month_sin','month_cos',*thunder_cols];candidates=[('full_baseline_hgb',base_features,'hgb'),('thunder_context_hgb',context,'hgb'),('full_thunder_hgb',base_features+thunder_cols,'hgb'),('full_thunder_logistic',base_features+thunder_cols,'logistic')];reports={};table=None;folds=source_c['rolling_oof']
 for order,(name,features,estimator) in enumerate(candidates):
  parts=[]
  for fold,definition in enumerate(folds):
   fit=pd.concat([years[y] for y in definition['fit_years']],ignore_index=True);check=years[definition['check_year']];model=make_model({'estimator':estimator},features);model.fit(fit[features+['state']],fit.label);rows=check[['sample_id','year','spatial_block100km','label']].copy();rows['score']=model.predict_proba(check[features+['state']])[:,1];rows['fold']=fold;parts.append(rows);print(f'{name} fold {fold}',flush=True)
  oof=pd.concat(parts,ignore_index=True);report=assess(oof.label,oof.score);report.update({'candidate_order':order,'features':features});reports[name]=report
  if table is None:table=oof.drop(columns='score').copy()
  table['score_'+name]=oof.score.to_numpy()
 selected=max(reports,key=lambda n:(reports[n]['best_precision_at_recall_90'],reports[n]['average_precision'],-reports[n]['candidate_order']));features=reports[selected]['features'];estimator=next(e for n,f,e in candidates if n==selected);allfit=pd.concat(list(years.values()),ignore_index=True);model=make_model({'estimator':estimator},features);model.fit(allfit[features+['state']],allfit.label);joblib.dump(model,out/'selected_model_for_future_acceptance.joblib');table['score']=table['score_'+selected];table['threshold']=reports[selected]['threshold'];table['predicted']=table.score>=table.threshold;table.to_csv(out/'selected_rolling_oof_predictions.csv.gz',index=False,compression='gzip',float_format='%.17g');selection={'selected_candidate':selected,'candidate_reports':reports,'interim_70_70':reports[selected]['joint_70'],'primary_90_90':reports[selected]['joint_90'],'frozen_for_future_acceptance':True,'acceptance_evaluated':False};write(out/'selection_frozen_for_future_acceptance.json',selection);evaluation={'status':'complete_development_isd_thunder_augmentation','selection':selection,'rows':len(allfit),'positives':int(allfit.label.sum()),'thunder_manifest_sha256':sha256(ROOT/c['thunder_manifest']),'outer_evaluation_performed':False,'acceptance_2024_evaluated':False,'acceptance_2025_evaluated':False,'south_africa_reused':False,'operationally_ready':False,'event_level_lightning_used':False};write(out/'evaluation.json',evaluation);(out/'experiment_config.json').write_bytes(CONFIG.read_bytes());write(out/'manifest.json',{'files':{p.name:sha256(p) for p in out.iterdir() if p.is_file() and p.name!='manifest.json'}});print(json.dumps({'selected':selected,'reports':reports},indent=2))
if __name__=='__main__':main()