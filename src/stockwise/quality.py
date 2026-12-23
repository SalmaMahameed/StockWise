"""Quality checks distinguish failures, expected missing values, and warnings."""
import numpy as np
import pandas as pd
from .data import KEYS,FKS

def check_quality(t:dict[str,pd.DataFrame])->pd.DataFrame:
 rows=[]
 def add(check,count,details,expected=False):
  rows.append({'check':check,'exceptions':int(count),'status':'passed' if count==0 else ('expected' if expected else 'failed'),'details':details})
 for name,keys in KEYS.items():
  add(f'Unique key: {name}',t[name].duplicated(keys).sum(),'Duplicates in the declared key')
  add(f'Complete key: {name}',t[name][keys].isna().any(axis=1).sum(),'Key fields cannot be missing')
 for a,c,b,k in FKS:
  add(f'Foreign key: {a}.{c}',(~t[a][c].isin(t[b][k])).sum(),f'Reference to {b}.{k}')
 for name,df in t.items():
  expected={'calendar':{'event_name_he','event_type'},'orders':{'actual_delivery_date'},'holdout':{'predicted_units_sold'}}.get(name,set())
  unexpected=df.drop(columns=list(expected),errors='ignore').isna().sum().sum()
  add(f'Unexpected missing values: {name}',unexpected,'Fields not explicitly allowed to be missing')
  for col in sorted(expected):
   add(f'Expected missing values: {name}.{col}',df[col].isna().sum(),'No event / pending delivery / unlabeled forecast template',True)
  for col in df.select_dtypes(include='number').columns:
   if col not in ['quantity_delta','predicted_units_sold']:
    add(f'Nonnegative values: {name}.{col}',(df[col]<0).sum(),'Negative inventory movements are allowed only in the movement quantity field')
 s=t['sales'];inv=t['inventory'];k=KEYS['sales']
 merged=s.merge(inv,on=k,how='outer',indicator=True,validate='one_to_one')
 add('Sales and inventory key reconciliation',(merged['_merge']!='both').sum(),'One-to-one join')
 add('Sales quantity reconciliation',(merged['units_sold']!=merged['sold_units']).sum(),'Sales quantities versus inventory ledger')
 closing=inv.opening_stock_units+inv.received_units-inv.waste_units-inv.sold_units+inv.returned_units
 add('Inventory balance',(closing!=inv.closing_stock_units).sum(),'Opening + receipts - waste - sales + returns')
 ordered=inv.sort_values(['store_id','product_id','date'])
 prev=ordered.groupby(['store_id','product_id']).closing_stock_units.shift(1)
 add('Inventory continuity',((ordered.opening_stock_units!=prev)&prev.notna()).sum(),'Opening stock versus the preceding closing stock')
 for name in ['sales','inventory']:
  size=t[name].groupby(['store_id','product_id']).size()
  add(f'Daily coverage: {name}',int((size!=974).sum()),'974 days for each of 240 product-store pairs')
  add(f'Information cutoff: {name}',(t[name].date>pd.Timestamp('2026-08-31')).sum(),'No observations after the cutoff')
 add('Zero-sales flag',(s.zero_sales_flag.ne(s.units_sold.eq(0).astype(int))).sum(),'Consistency with the source flag')
 add('End-of-day stockout flag',(merged.stockout_end_flag.ne(merged.closing_stock_units.eq(0).astype(int))).sum(),'Flag consistency; this does not measure unfulfilled demand')
 add('Revenue',(np.abs(s.revenue_ils-s.units_sold*s.unit_price_ils)>0.011).sum(),'Allow one agora of rounding error')
 add('Promotion end date',(t['promotions'].end_date<t['promotions'].start_date).sum(),'Start must be on or before end')
 add('Discount range',((t['promotions'].discount_percent<0)|(t['promotions'].discount_percent>100)).sum(),'Discount percentage between zero and one hundred')
 ol=t['order_lines']
 packs=ol.merge(t['products'][['product_id','order_pack_size']],on='product_id')
 add('Historical pack-size multiples',(packs.ordered_units%packs.order_pack_size!=0).sum(),'Ordered quantity must be divisible by pack size')
 add('Order line value',(np.abs(ol.ordered_units*ol.unit_cost_ils-ol.line_total_ils)>0.011).sum(),'Unit cost multiplied by quantity')
 order_total=ol.groupby('purchase_order_id').line_total_ils.sum()
 add('Order header value',(np.abs(t['orders'].set_index('purchase_order_id').order_value_ils-order_total)>0.011).sum(),'Compare header value with summed line values')
 # Do not delete negative movements: waste is valid business activity.
 mov=t['movements'].groupby(k+['movement_type']).quantity_delta.sum().unstack(fill_value=0)
 joined=inv.set_index(k).join(mov,how='left').fillna(0)
 for mt,col,sign in [('RECEIPT','received_units',1),('RETURN','returned_units',1),('WASTE','waste_units',-1)]:
  if mt in joined: add(f'Movement reconciliation {mt}',(joined[mt]*sign!=joined[col]).sum(),'Source movements versus the daily ledger')
 # Additional read-only check: in-transit inventory versus open purchase orders.
 cutoff=s.date.max()
 orders=t['orders'];pending=orders[(orders.order_date<=cutoff)&(orders.actual_delivery_date.isna()|(orders.actual_delivery_date>cutoff))].merge(t['order_lines'],on='purchase_order_id')
 open_qty=pending.groupby(['store_id','product_id']).ordered_units.sum()
 end=inv[inv.date==cutoff].set_index(['store_id','product_id'])
 mismatch=(end.in_transit_units!=open_qty.reindex(end.index,fill_value=0)).sum()
 rows.append({'check':'Reconcile in-transit stock with open orders at the cutoff','exceptions':int(mismatch),'status':'requires_review' if mismatch else 'passed','details':'Source data are not automatically corrected; block recommendations for inconsistent pairs'})
 return pd.DataFrame(rows)
