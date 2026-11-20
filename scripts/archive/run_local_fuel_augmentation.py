"""Run rolling temporal fuel-wetness ablation on local WFIGS+weather cohorts."""
from __future__ import annotations
import hashlib,json
from pathlib import Path
import joblib,pandas as pd
from scripts.run_local_terrain_augmentation import make_model,assess
ROOT=Path(__file__).resolve().parents[1]; CONFIG=ROOT/'config/local_fuel_augmentation_v1.json'
def sha256(p):
 d=hashlib.sha256();
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def write_json(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
def main():
 c=json.loads(CONFIG.read_text());out=ROOT/c['artifact_root'];out.mkdir(parents=True,exist_ok=True)
 if (out/'evaluation.json').exists():raise ValueError('Fuel augmentation already exists')
 base=json.loads((ROOT/c['weather_evaluation']).read_text());base_features=base['selection']['candidate_reports']['history_weather_hgb']['features']
 fuel=pd.read_csv(ROOT/c['fuel_daily'],low_memory=False);fuel['date']=pd.to_datetime(fuel.date);fuel=fuel.sort_values(['spatial_block100km','date']);keys=fuel.spatial_block100km;features=[]
 for variable in ['GWETROOT','GWETTOP']:
  shifted=fuel.groupby('spatial_block100km',sort=False)[variable].shift(c['latest_source_day_before_issue'])
  for window in c['windows_days']:
   roll=shifted.groupby(keys,sort=False).rolling(window,min_periods=window);name=f'power_{variable.lower()}_mean_{window}d';fuel[name]=roll.mean().reset_index(level=0,drop=True).to_numpy();features.append(name)
   name=f'power_{variable.lower()}_min_{window}d';fuel[name]=roll.min().reset_index(level=0,drop=True).to_numpy();features.append(name)
 fuel=fuel[['spatial_block100km','date',*features]].rename(columns={'date':'issue_date'});years={}
 for year in range(2018,2024):
  f=pd.read_csv(ROOT/c['weather_cohort_root']/f'cohort_weather_{year}.csv.gz',low_memory=False);f['issue_date']=pd.to_datetime(f.issue_date);f=f.merge(fuel,on=['spatial_block100km','issue_date'],how='left',validate='many_to_one');
  if f[features].isna().any().any():raise ValueError('Fuel merge incomplete')
  years[year]=f
 candidates=[('weather_hgb',False,'hgb'),('weather_fuel_hgb',True,'hgb'),('weather_fuel_logistic',True,'logistic')];reports={};score_table=None
 for order,(name,use_fuel,estimator) in enumerate(candidates):
  numeric=base_features+(features if use_fuel else []);parts=[]
  for fold,definition in enumerate(c['rolling_oof']):
   fit=pd.concat([years[y] for y in definition['fit_years']],ignore_index=True);check=years[definition['check_year']];model=make_model({'estimator':estimator},numeric);model.fit(fit[numeric+['state']],fit.label);r=check[['sample_id','year','spatial_block100km','label']].copy();r['score']=model.predict_proba(check[numeric+['state']])[:,1];r['fold']=fold;parts.append(r);print(f'{name} fold {fold}: {len(fit):,}/{len(check):,}',flush=True)
  oof=pd.concat(parts,ignore_index=True);rep=assess(oof.label,oof.score);rep.update({'candidate_order':order,'features':numeric});reports[name]=rep
  if score_table is None:score_table=oof.drop(columns='score').copy()
  score_table['score_'+name]=oof.score.to_numpy()
 selected=max(reports,key=lambda n:(reports[n]['average_precision'],reports[n]['best_precision_at_recall_90'],-reports[n]['candidate_order']));improvement=reports[selected]['average_precision']/reports['weather_hgb']['average_precision']-1;allfit=pd.concat(list(years.values()),ignore_index=True);estimator=next(e for n,u,e in candidates if n==selected);numeric=reports[selected]['features'];model=make_model({'estimator':estimator},numeric);model.fit(allfit[numeric+['state']],allfit.label);joblib.dump(model,out/'selected_model_for_future_acceptance.joblib');score_table['score']=score_table['score_'+selected];score_table['threshold']=reports[selected]['threshold'];score_table['predicted']=score_table.score>=score_table.threshold;score_table.to_csv(out/'selected_rolling_oof_predictions.csv.gz',index=False,compression='gzip',float_format='%.17g')
 selection={'selected_candidate':selected,'candidate_reports':reports,'relative_ap_improvement':improvement,'material_improvement':improvement>=c['minimum_relative_ap_improvement'],'joint_70':reports[selected]['joint_70'],'joint_90':reports[selected]['joint_90'],'frozen_for_future_acceptance':True,'acceptance_evaluated':False};write_json(out/'selection_frozen_for_future_acceptance.json',selection);evaluation={'status':'complete_development_fuel_augmentation','selection':selection,'rows':len(allfit),'positives':int(allfit.label.sum()),'fuel_manifest_sha256':sha256(ROOT/c['fuel_manifest']),'outer_evaluation_performed':False,'earth_engine_used':False,'acceptance_evaluated':False,'south_africa_reused':False,'operationally_ready':False};write_json(out/'evaluation.json',evaluation);(out/'experiment_config.json').write_bytes(CONFIG.read_bytes());files=[p for p in out.iterdir() if p.is_file() and p.name!='manifest.json'];write_json(out/'manifest.json',{'files':{p.name:sha256(p) for p in sorted(files)},'operationally_ready':False,'acceptance_evaluated':False});print(json.dumps({'selected':selected,'reports':reports,'relative_ap_improvement':improvement,'joint_70':reports[selected]['joint_70'],'joint_90':reports[selected]['joint_90']},indent=2))
if __name__=='__main__':main()