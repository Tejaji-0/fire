"""Run frozen rolling temporal MODIS/gridMET ablations."""

import hashlib, json
from pathlib import Path
import joblib, numpy as np, pandas as pd
from scripts.run_local_terrain_augmentation import assess, make_model

ROOT=Path(__file__).resolve().parents[1]; CONFIG=ROOT/'config/local_modis_augmentation_v1.json'
def sha256(p):
 d=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def write_json(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n')
def main():
 c=json.loads(CONFIG.read_text()); out=ROOT/c['artifact_root'];out.mkdir(parents=True,exist_ok=True)
 if (out/'evaluation.json').exists():raise ValueError('MODIS augmentation already exists')
 manifest=json.loads((ROOT/c['modis_manifest']).read_text())
 if manifest['acceptance_2024_accessed'] or manifest['acceptance_2025_accessed']:raise ValueError('Acceptance firewall failed')
 base=json.loads((ROOT/c['weather_evaluation']).read_text());base_features=base['selection']['candidate_reports']['history_weather_hgb']['features'];years={};grid_cols=modis_cols=None
 for year in range(2018,2024):
  frame=pd.read_csv(ROOT/c['weather_cohort_root']/f'cohort_weather_{year}.csv.gz',low_memory=False)
  grid=pd.read_csv(ROOT/c['gridmet_root']/f'gridmet_features_{year}.csv.gz',low_memory=False);modis=pd.read_csv(ROOT/c['modis_root']/f'modis_vi_features_{year}.csv.gz',low_memory=False)
  if grid_cols is None:grid_cols=[x for x in grid if x!='sample_id']
  if modis_cols is None:modis_cols=[x for x in modis if x not in {'sample_id','modis_quality'}]
  quality=modis.pop('modis_quality').fillna(65535).to_numpy(dtype=np.int64);modis['modis_modland_qa']=quality&3;modis['modis_usefulness']=(quality>>2)&15;modis['modis_aerosol']=(quality>>6)&3;modis['modis_adjacent_cloud']=(quality>>8)&1;modis['modis_mixed_cloud']=(quality>>10)&1;modis['modis_land_water']=(quality>>11)&7;modis['modis_snow']=(quality>>14)&1;modis['modis_shadow']=(quality>>15)&1
  decoded=[x for x in modis if x.startswith('modis_') and x not in modis_cols and x!='sample_id'];modis_cols=list(dict.fromkeys(modis_cols+decoded))
  frame=frame.merge(grid,on='sample_id',validate='one_to_one').merge(modis,on='sample_id',validate='one_to_one');years[year]=frame
 candidates=[('weather_hgb',base_features,'hgb'),('weather_gridmet_hgb',base_features+grid_cols,'hgb'),('weather_modis_hgb',base_features+modis_cols,'hgb'),('weather_gridmet_modis_hgb',base_features+grid_cols+modis_cols,'hgb'),('weather_gridmet_modis_logistic',base_features+grid_cols+modis_cols,'logistic')];reports={};table=None
 for order,(name,numeric,estimator) in enumerate(candidates):
  parts=[]
  for fold,definition in enumerate(c['rolling_oof']):
   fit=pd.concat([years[y] for y in definition['fit_years']],ignore_index=True);check=years[definition['check_year']];model=make_model({'estimator':estimator},numeric);model.fit(fit[numeric+['state']],fit.label);r=check[['sample_id','year','spatial_block100km','label']].copy();r['score']=model.predict_proba(check[numeric+['state']])[:,1];r['fold']=fold;parts.append(r);print(f'{name} fold {fold}',flush=True)
  oof=pd.concat(parts,ignore_index=True);report=assess(oof.label,oof.score);report.update({'candidate_order':order,'features':numeric});reports[name]=report
  if table is None:table=oof.drop(columns='score').copy()
  table['score_'+name]=oof.score.to_numpy()
 selected=max(reports,key=lambda n:(reports[n]['best_precision_at_recall_90'],reports[n]['average_precision'],-reports[n]['candidate_order']));numeric=reports[selected]['features'];estimator=next(e for n,f,e in candidates if n==selected);allfit=pd.concat(list(years.values()),ignore_index=True);model=make_model({'estimator':estimator},numeric);model.fit(allfit[numeric+['state']],allfit.label);joblib.dump(model,out/'selected_model_for_future_acceptance.joblib');table['score']=table['score_'+selected];table['threshold']=reports[selected]['threshold'];table['predicted']=table.score>=table.threshold;table.to_csv(out/'selected_rolling_oof_predictions.csv.gz',index=False,compression='gzip',float_format='%.17g')
 selection={'selected_candidate':selected,'candidate_reports':reports,'interim_70_70':reports[selected]['joint_70'],'primary_90_90':reports[selected]['joint_90'],'frozen_for_future_acceptance':True,'acceptance_evaluated':False};write_json(out/'selection_frozen_for_future_acceptance.json',selection);evaluation={'status':'complete_development_modis_augmentation','selection':selection,'rows':len(allfit),'positives':int(allfit.label.sum()),'modis_manifest_sha256':sha256(ROOT/c['modis_manifest']),'outer_evaluation_performed':False,'acceptance_2024_evaluated':False,'acceptance_2025_evaluated':False,'south_africa_reused':False,'earth_engine_used':False,'operationally_ready':False};write_json(out/'evaluation.json',evaluation);(out/'experiment_config.json').write_bytes(CONFIG.read_bytes());write_json(out/'manifest.json',{'files':{p.name:sha256(p) for p in out.iterdir() if p.is_file() and p.name!='manifest.json'}});print(json.dumps({'selected':selected,'reports':reports},indent=2))
if __name__=='__main__':main()