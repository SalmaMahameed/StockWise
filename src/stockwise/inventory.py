"""Initial purchasing policy. A 95% planning parameter is not a service guarantee."""
from math import ceil,sqrt
from statistics import NormalDist
import numpy as np
import pandas as pd
from .data import save_csv,dump_json

PARAMETERS={'service_target':0.95,'review_days':7,'holding_cost_fraction_per_day':0.0005,'order_cost_ils':20.0}

def plan_order(forecast,on_hand,on_order,lead_days,lead_std,daily_error_std,pack_size,review_days=7,service_target=0.95):
 values=[on_hand,on_order,lead_days,lead_std,daily_error_std,pack_size,review_days]
 f=np.asarray(forecast,dtype=float)
 if f.ndim!=1 or not len(f) or not np.isfinite(f).all() or (f<0).any():raise ValueError('Forecast is missing, negative, or invalid')
 if not all(np.isfinite(x) and x>=0 for x in values) or lead_days<1 or pack_size<1 or review_days<1:raise ValueError('Invalid inventory or supplier parameters')
 if int(pack_size)!=pack_size or int(lead_days)!=lead_days:raise ValueError('Lead time and pack size must be integers')
 if not 0.5<service_target<1:raise ValueError('Service target must be between 0.5 and 1')
 L=int(lead_days);R=int(review_days)
 if len(f)<L+R:raise ValueError('Forecast is shorter than lead time plus review window')
 mu=float(f[:L].mean());lead=float(f[:L].sum())
 safety=float(NormalDist().inv_cdf(service_target)*sqrt(L*daily_error_std**2+mu**2*lead_std**2))
 reorder=lead+safety;position=float(on_hand+on_order);target=float(f[:L+R].sum()+safety)
 quantity=int(max(0,ceil((target-position)/pack_size))*pack_size) if position<=reorder else 0
 cover=float(on_hand/max(float(f[:min(28,len(f))].mean()),1e-9))
 return {'lead_demand':lead,'safety_stock':safety,'reorder_point':reorder,'inventory_position':position,'target_stock':target,'recommended_units':quantity,'on_hand_days':cover}

def open_orders(t,cutoff):
 cutoff=pd.Timestamp(cutoff)
 orders=t['orders'];known=orders[(orders.order_date<=cutoff)&(orders.actual_delivery_date.isna()|(orders.actual_delivery_date>cutoff))].copy()
 # Compare delivery dates to reconstruct whether a delivery had arrived by the cutoff only.
 # An actual post-cutoff delivery date is not used to predict future arrivals.
 return known.drop(columns='actual_delivery_date').merge(t['order_lines'],on='purchase_order_id',validate='one_to_many')

def produce_recommendations(t,results,root):
 space=results['space'];cutoff=pd.Timestamp('2026-08-31');decision=cutoff+pd.Timedelta(days=1)
 base=space.static.merge(t['suppliers'],left_on='primary_supplier_id',right_on='supplier_id',suffixes=('','_supplier'))
 base=base.merge(t['inventory'][t['inventory'].date==cutoff],on=['store_id','product_id']).merge(t['stores'][['store_id','city_he']],on='store_id')
 forecast=results['holdout'].pivot(index='date',columns=['store_id','product_id'],values='predicted_units_sold').reindex(columns=space.pairs).to_numpy()
 pending=open_orders(t,cutoff)
 bypending=pending.groupby(['store_id','product_id']).ordered_units.sum().reindex(space.pairs,fill_value=0)
 mismatch=0;rows=[]
 for i,r in base.iterrows():
  plan=plan_order(forecast[:,i],r.closing_stock_units,r.in_transit_units,int(r.nominal_lead_time_days),r.lead_time_std_days,float(results['sigma'][i]),int(r.order_pack_size))
  known=pending[(pending.store_id==r.store_id)&(pending.product_id==r.product_id)]
  scheduled_late=bool((known.expected_delivery_date<=cutoff).any())
  consistent=float(bypending.iloc[i])==r.in_transit_units
  if not consistent:mismatch+=1
  if not consistent:plan['recommended_units']=0
  q=plan['recommended_units'];lead=int(r.nominal_lead_time_days)
  reason=(f"Inventory position {plan['inventory_position']:.1f}, reorder point {plan['reorder_point']:.1f}; order in packs of {r.order_pack_size} units." if q else f"Inventory position {plan['inventory_position']:.1f} exceeds reorder point {plan['reorder_point']:.1f}; no order is recommended now.")
  if not consistent:reason='Purchase recommendation blocked: in-transit stock differs from open-order quantities. Investigate the discrepancy before deciding.'
  warnings=[]
  if not consistent:warnings.append(f'Reported in-transit units: {r.in_transit_units}; open-order units: {bypending.iloc[i]}')
  if scheduled_late:warnings.append('An open order is overdue; contact the supplier')
  if r.in_transit_units>0:warnings.append('In-transit stock counts toward inventory position but is not physically available; check arrival timing')
  if plan['on_hand_days']>r.shelf_life_days:warnings.append('On-hand coverage exceeds shelf life; batch-age data are unavailable')
  risk='Stockout risk' if plan['on_hand_days']<lead else ('High coverage' if plan['on_hand_days']>max(lead+7,r.shelf_life_days) else 'Monitor')
  if not consistent:risk='Data discrepancy'
  rows.append({'data_status':'passed' if consistent else 'requires_review','pending_orders_units':int(bypending.iloc[i]),'store_id':r.store_id,'city_he':r.city_he,'product_id':r.product_id,'product_name_he':r.product_name_he,'supplier_id':r.supplier_id,'supplier_name_he':r.supplier_name_he,'as_of':cutoff.date().isoformat(),'decision_date':decision.date().isoformat(),'closing_stock_units':int(r.closing_stock_units),'in_transit_units':int(r.in_transit_units),'nominal_lead_time_days':lead,'order_pack_size':int(r.order_pack_size),'shelf_life_days':int(r.shelf_life_days),**plan,'recommended_order_date':decision.date().isoformat() if q else '', 'expected_arrival_date':(decision+pd.Timedelta(days=lead)).date().isoformat() if q else '', 'estimated_purchase_cost_ils':round(q*r.unit_cost_ils,2),'risk':risk,'reason_he':reason,'warnings_he':' | '.join(warnings)})
 df=pd.DataFrame(rows);save_csv(df,root/'outputs/recommendations.csv')
 dump_json(PARAMETERS|{'as_of':cutoff.date().isoformat(),'decision_date':decision.date().isoformat(),'recommendations':int((df.recommended_units>0).sum()),'total_recommended_units':int(df.recommended_units.sum()),'in_transit_reconciliation_mismatches':mismatch,'blocked_recommendations':mismatch,'assumptions':['Observed sales are a demand proxy, not latent demand','Daily error calibrated on folds 1 and 2; normal approximation and independent-day assumption','No customer backorders or budget optimization','No batch age; shelf life is a warning, not a full expiry model','Purchase cost is shown; total-cost quantity optimization is not implemented','Nominal lead time; overdue orders require human review']},root/'reports/inventory_assumptions.json')
 return df

def simulate(t,results,root):
 """Simplified comparison with identical initial inventory, demand proxy, and cost assumptions."""
 space=results['space'];cutoff=pd.Timestamp('2026-07-01');days=pd.date_range(cutoff+pd.Timedelta(days=1),periods=61)
 pairs=space.pairs;n=len(pairs)
 params=space.static.merge(t['suppliers'],left_on='primary_supplier_id',right_on='supplier_id')
 history=t['inventory'][t['inventory'].date<=cutoff]
 snapshot=history[history.date==cutoff].set_index(['store_id','product_id']).reindex(pairs)
 lead=params.nominal_lead_time_days.to_numpy(int);leadstd=params.lead_time_std_days.to_numpy(float);pack=params.order_pack_size.to_numpy(int)
 unitcost=params.unit_cost_ils.to_numpy(float);margin=np.maximum(params.list_price_ils.to_numpy()-unitcost,0)
 # Historical waste rate only; no reconstruction of batch age.
 hist=history.assign(exposure=history.opening_stock_units+history.received_units)
 rates=hist.groupby(['store_id','product_id'])[['waste_units','exposure']].sum().reindex(pairs)
 waste_rate=(rates.waste_units/rates.exposure.replace(0,np.nan)).fillna(0).clip(0,0.5).to_numpy()
 demand=space.sales.loc[days].to_numpy(float)
 chosen=results['validation'][(results['validation'].model==results['selected'])&(results['validation'].fold==3)]
 pred=chosen.pivot(index='date',columns=['store_id','product_id'],values='prediction').reindex(index=days,columns=pairs).to_numpy()
 mean28=space.history(cutoff)[-28:].mean(axis=0)
 pending=open_orders(t,cutoff)
 pending_sum=pending.groupby(['store_id','product_id']).ordered_units.sum().reindex(pairs,fill_value=0).to_numpy()
 valid=snapshot.in_transit_units.to_numpy()==pending_sum
 excluded=pairs[~valid].to_frame(index=False)
 excluded['reported_in_transit']=snapshot.in_transit_units.to_numpy()[~valid]
 excluded['pending_order_units']=pending_sum[~valid]
 save_csv(excluded,root/'reports/simulation_excluded_pairs.csv')
 # Do not repair the source or compare inconsistent states; use a documented subset.
 pairs=pairs[valid];n=len(pairs);snapshot=snapshot.iloc[np.flatnonzero(valid)]
 lead=lead[valid];leadstd=leadstd[valid];pack=pack[valid];unitcost=unitcost[valid];margin=margin[valid]
 waste_rate=waste_rate[valid];demand=demand[:,valid];pred=pred[:,valid];mean28=mean28[valid]
 sigma=results['sigma'][valid]
 ids={pair:i for i,pair in enumerate(pairs)}
 initial_arrivals={}
 for _,r in pending.iterrows():
  if (r.store_id,r.product_id) not in ids:continue
  date=max(pd.Timestamp(r.expected_delivery_date),days[0])
  initial_arrivals.setdefault(date,np.zeros(n))[ids[(r.store_id,r.product_id)]]+=r.ordered_units
 output=[];traces=[]
 # No closed-holdout labels; both policies are evaluated in validation fold 3.
 for policy in ['trailing_mean28','forecast_policy']:
  onhand=snapshot.closing_stock_units.to_numpy(float).copy();onorder=snapshot.in_transit_units.to_numpy(float).copy()
  arrivals={d:a.copy() for d,a in initial_arrivals.items()}
  total={'orders':0,'ordered_units':0.,'holding_cost':0.,'ordering_cost':0.,'waste_units':0.,'waste_cost':0.,'unfilled_units':0.,'lost_margin_proxy':0.,'purchase_outlay':0.,'stockout_observations':0,'served_units':0.,'demand_proxy_units':float(demand.sum())}
  for j,date in enumerate(days):
   received=arrivals.pop(date,np.zeros(n));onhand+=received;onorder=np.maximum(onorder-received,0)
   daily_waste=np.floor(onhand*waste_rate);onhand-=daily_waste
   # Make replenishment decisions before observing the current day demand.
   for i in range(n):
    L=int(lead[i]);R=7
    if policy=='trailing_mean28':f=np.full(L+R,mean28[i])
    else:
     f=np.array([pred[k,i] if k<61 else pred[54+(k-61)%7,i] for k in range(j,j+L+R)])
    plan=plan_order(f,onhand[i],onorder[i],L,leadstd[i],sigma[i],int(pack[i]))
    q=plan['recommended_units']
    if q:
     arrival=date+pd.Timedelta(days=L)
     arrivals.setdefault(arrival,np.zeros(n))[i]+=q;onorder[i]+=q
     total['orders']+=1;total['ordered_units']+=q;total['ordering_cost']+=PARAMETERS['order_cost_ils'];total['purchase_outlay']+=q*unitcost[i]
   served=np.minimum(onhand,demand[j]);unfilled=demand[j]-served;onhand-=served
   total['served_units']+=float(served.sum());total['unfilled_units']+=float(unfilled.sum());total['stockout_observations']+=int((unfilled>0).sum())
   total['waste_units']+=float(daily_waste.sum());total['waste_cost']+=float((daily_waste*unitcost).sum());total['lost_margin_proxy']+=float((unfilled*margin).sum())
   holding=float((onhand*unitcost*PARAMETERS['holding_cost_fraction_per_day']).sum());total['holding_cost']+=holding
   traces.append({'policy':policy,'date':date,'on_hand_units':float(onhand.sum()),'unfilled_units':float(unfilled.sum()),'waste_units':float(daily_waste.sum()),'holding_cost':holding})
  total['ending_on_hand_units']=float(onhand.sum());total['ending_pipeline_units']=float(onorder.sum())
  total['fill_rate_proxy']=float(total['served_units']/demand.sum()*100)
  total['stockout_observation_rate']=float(total['stockout_observations']/demand.size*100)
  total['operating_cost_proxy']=sum(total[k] for k in ['holding_cost','ordering_cost','waste_cost','lost_margin_proxy'])
  output.append({'policy':policy,**total})
 frame=pd.DataFrame(output);save_csv(frame,root/'reports/simulation_results.csv');save_csv(pd.DataFrame(traces),root/'reports/simulation_daily.csv')
 dump_json({'period_start':str(days[0].date()),'period_end':str(days[-1].date()),'parameters':PARAMETERS,'included_series':n,'excluded_inconsistent_series':len(excluded),'overdue_initial_orders':'Overdue initial orders are assumed to arrive on simulation day one; no future actual delivery dates are used.','demand_proxy':'Observed validation sales, not latent demand','limitations':['No causal identification or demonstrated real-world savings','Historical sales are stockout-censored; the scenario does not recover lost demand','Fixed nominal lead times; no supplier-delay experiment','Daily waste follows historical rates, not an expiry-batch model','Purchasing outlay is separate; operating cost includes holding, ordering, waste, and a lost-margin proxy','Beyond day 61, repeat the last forecast week solely to compute target stock','Both policies share opening stock and initial pipeline; no customer backorders','Costs are scenario assumptions, not validated business estimates']},root/'reports/simulation_assumptions.json')
 return frame
