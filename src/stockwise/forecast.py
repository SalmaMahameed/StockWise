"""Prespecified comparison, chronological validation, and multistep forecasting."""
import time
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor
from .data import save_csv,dump_json
from .features import FeatureSpace,FEATURES,CATEGORICAL,baseline,recursive

ORIGINS=['2026-02-28','2026-04-30','2026-07-01']
HORIZON=61
LGB_PARAMS=dict(n_estimators=220,learning_rate=0.05,num_leaves=31,max_depth=-1,min_child_samples=80,colsample_bytree=0.9,reg_lambda=2.0,objective='regression',random_state=42,n_jobs=4,verbosity=-1,deterministic=True,force_col_wise=True)
XGB_PARAMS=dict(n_estimators=200,learning_rate=0.05,max_depth=6,min_child_weight=20,subsample=1.0,colsample_bytree=0.9,reg_lambda=5.0,objective='reg:squarederror',tree_method='hist',random_state=42,n_jobs=4)

def scores(y,p):
 y=np.asarray(y,dtype=float);p=np.asarray(p,dtype=float)
 if y.shape!=p.shape or not np.isfinite(y).all() or not np.isfinite(p).all():raise ValueError('Invalid inputs for metric calculation')
 den=float(np.abs(y).sum());e=p-y
 return {'MAE':float(np.abs(e).mean()),'WAPE':float(np.abs(e).sum()/den*100) if den>0 else None,'Bias':float(e.mean()),'RMSE':float(np.sqrt(np.square(e).mean())),'n':int(y.size)}

def make_model(name):
 if name=='lightgbm':return LGBMRegressor(**LGB_PARAMS)
 if name=='xgboost':return XGBRegressor(**XGB_PARAMS)
 raise ValueError('Unknown model')

def fit(name,X,y):
 m=make_model(name)
 if name=='lightgbm':m.fit(X,y,categorical_feature=CATEGORICAL)
 else:m.fit(X,y)
 return m

def predict_frame(space,pred,cutoff,model,actual=True):
 dates=pd.date_range(pd.Timestamp(cutoff)+pd.Timedelta(days=1),periods=len(pred))
 frame=pd.DataFrame({'date':np.repeat(dates,len(space.pairs)),'store_id':np.tile(space.static.store_id,len(dates)),'product_id':np.tile(space.static.product_id,len(dates)),'prediction':pred.reshape(-1)})
 frame['origin']=cutoff;frame['model']=model
 if actual:frame['actual']=space.sales.loc[dates].to_numpy().reshape(-1)
 return frame

def run_forecasting(t,root):
 space=FeatureSpace(t);rows=[];frames=[];run_times=[];selected=None
 for fold,origin in enumerate(ORIGINS,1):
  print(f'Validation fold {fold}: forecast origin {origin}',flush=True)
  X,y=space.training(origin)
  for name in ['seasonal_naive','weekday_mean4','lightgbm','xgboost']:
   start=time.perf_counter()
   if name in ['seasonal_naive','weekday_mean4']:
    pred=baseline(space.history(origin),HORIZON,name)
   else:
    model=fit(name,X,y)
    pred=recursive(space,model,origin,HORIZON)
   frame=predict_frame(space,pred,origin,name);frame['fold']=fold;frames.append(frame)
   row={'fold':fold,'origin':origin,'model':name,**scores(frame.actual,frame.prediction),'seconds':round(time.perf_counter()-start,3)}
   rows.append(row);print(row,flush=True)
  if fold==2:
   # Freeze model selection before the third window; do not tune on its results.
   prior=pd.concat(frames,ignore_index=True)
   selection={name:scores(g.actual,g.prediction)['WAPE'] for name,g in prior.groupby('model')}
   selected=min(selection,key=selection.get)
   dump_json({'selection_rule':'Minimum pooled WAPE over the first two validation windows only','scores':selection,'selected_model':selected,'third_fold_used_for_selection':False,'lgb_params':LGB_PARAMS,'xgb_params':XGB_PARAMS,'features':FEATURES},root/'reports/model_selection.json')
 all_preds=pd.concat(frames,ignore_index=True)
 metrics=pd.DataFrame(rows);save_csv(metrics,root/'reports/validation_metrics.csv');save_csv(all_preds,root/'outputs/validation_predictions.csv')
 enriched=all_preds.merge(t['products'][['product_id','category_he']],on='product_id').merge(t['stores'][['store_id','city_he']],on='store_id')
 for label,group in [('store',['fold','model','store_id','city_he']),('category',['fold','model','category_he']),('product',['fold','model','product_id'])]:
  result=[]
  for keys,g in enriched.groupby(group):result.append(dict(zip(group,keys))|scores(g.actual,g.prediction))
  save_csv(pd.DataFrame(result),root/f'reports/metrics_by_{label}.csv')
 # Metrics by horizon expose error accumulation across the 61-day forecast.
 enriched['horizon']=(pd.to_datetime(enriched.date)-pd.to_datetime(enriched.origin)).dt.days
 horizon_rows=[]
 for (fold,model,block),g in enriched.assign(horizon_block=((enriched.horizon-1)//7)+1).groupby(['fold','model','horizon_block']):
  horizon_rows.append({'fold':fold,'model':model,'horizon_block':int(block),**scores(g.actual,g.prediction)})
 save_csv(pd.DataFrame(horizon_rows),root/'reports/metrics_by_horizon.csv')
 print('Final training through 2026-08-31; holdout labels are unavailable',flush=True)
 cutoff='2026-08-31';X,y=space.training(cutoff)
 if selected in ['lightgbm','xgboost']:
  model=fit(selected,X,y)
  final=recursive(space,model,cutoff,HORIZON)
  if selected=='lightgbm':model.booster_.save_model(str(root/'models/lightgbm.txt'))
  else:model.save_model(root/'models/xgboost.json')
  save_csv(pd.DataFrame({'feature':FEATURES,'importance':model.feature_importances_}).sort_values('importance',ascending=False),root/'reports/feature_importance.csv')
 else:final=baseline(space.history(cutoff),HORIZON,selected)
 predictions=predict_frame(space,final,cutoff,selected,False)
 template=t['holdout'].drop(columns='predicted_units_sold')
 output=template.merge(predictions[['date','store_id','product_id','prediction']],on=['date','store_id','product_id'],how='left',validate='one_to_one').rename(columns={'prediction':'predicted_units_sold'})
 assert len(output)==14640 and output.predicted_units_sold.notna().all() and (output.predicted_units_sold>=0).all()
 save_csv(output,root/'outputs/holdout_predictions.csv')
 # Daily forecast error for safety stock; calibrate using folds 1 and 2 only.
 residuals=all_preds[(all_preds.model==selected)&(all_preds.fold<=2)].copy()
 residuals['error']=residuals.actual-residuals.prediction
 sigma=residuals.groupby(['store_id','product_id']).error.std().reindex(space.pairs).to_numpy()
 return {'space':space,'selected':selected,'metrics':metrics,'validation':all_preds,'holdout':output,'sigma':sigma}
