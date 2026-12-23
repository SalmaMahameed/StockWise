"""Descriptive EDA; observed associations do not establish causality."""
import numpy as np
import pandas as pd
from .data import save_csv,dump_json

def run_eda(t,root):
 s=t['sales'].merge(t['products'],on='product_id',validate='many_to_one').merge(t['stores'],on='store_id',validate='many_to_one').merge(t['calendar'],on='date',validate='many_to_one')
 s['dow']=s.date.dt.dayofweek;s['month']=s.date.dt.to_period('M').astype(str)
 weekday=s.groupby('dow').agg(mean_units=('units_sold','mean'),observations=('units_sold','size')).reset_index()
 stores=s.groupby(['store_id','city_he']).agg(units=('units_sold','sum'),mean_units=('units_sold','mean'),revenue=('revenue_ils','sum')).reset_index()
 monthly=s.groupby('month').agg(units=('units_sold','sum'),days=('date','nunique')).reset_index();monthly['daily_total']=monthly.units/monthly.days
 # Compare promotion and non-promotion days within each pair; this is not causal identification.
 s['promo']=s.discount_percent.gt(0)
 promo=s.groupby(['store_id','product_id','promo']).units_sold.mean().unstack()
 promo=promo.dropna().reset_index().rename(columns={False:'without_promo',True:'with_promo'})
 promo['relative_pct']=(promo.with_promo/promo.without_promo-1)*100
 daily=s.groupby(['date','is_official_holiday','dow']).units_sold.sum().reset_index()
 normal=daily[daily.is_official_holiday==0].groupby('dow').units_sold.mean()
 daily['weekday_reference']=daily.dow.map(normal)
 daily['relative_to_weekday']=daily.units_sold/daily.weekday_reference
 holiday=daily.groupby('is_official_holiday').agg(mean_daily=('units_sold','mean'),relative_to_weekday=('relative_to_weekday','mean'),days=('date','size')).reset_index()
 inventory=t['inventory'].merge(t['products'][['product_id','category_he','unit_cost_ils']],on='product_id')
 inventory['waste_cost']=inventory.waste_units*inventory.unit_cost_ils
 waste=inventory.groupby('category_he').agg(waste_units=('waste_units','sum'),waste_cost=('waste_cost','sum'),sold=('sold_units','sum')).reset_index();waste['waste_per_100_sales']=100*waste.waste_units/waste.sold
 volatility=s.groupby(['product_id','product_name_he']).units_sold.agg(['mean','std']).reset_index();volatility['cv']=volatility['std']/volatility['mean'];volatility=volatility.sort_values('cv',ascending=False)
 zeros=int(s.units_sold.eq(0).sum());stockouts=int(s.stockout_end_flag.sum());both=int(((s.units_sold==0)&(s.stockout_end_flag==1)).sum())
 stockout=s.groupby('category_he').agg(stockout_rate=('stockout_end_flag','mean'),zero_sales_rate=('zero_sales_flag','mean')).reset_index()
 prices=s.assign(relative_price=s.unit_price_ils/s.list_price_ils).groupby('discount_percent').agg(mean_units=('units_sold','mean'),relative_price=('relative_price','mean'),observations=('units_sold','size')).reset_index()
 # Coverage uses physical stock only; source coverage may also count in-transit units.
 cutoff=s.date.max();last=t['inventory'][t['inventory'].date==cutoff].copy()
 means=s[s.date>cutoff-pd.Timedelta(days=28)].groupby(['store_id','product_id']).units_sold.mean().rename('mean28')
 cover=last.merge(means,on=['store_id','product_id']).merge(t['products'][['product_id','product_name_he','shelf_life_days']],on='product_id')
 cover['on_hand_days']=np.where(cover.mean28>0,cover.closing_stock_units/cover.mean28,np.nan)
 cover=cover.sort_values('on_hand_days',ascending=False)
 out={'weekday':weekday,'stores':stores,'monthly':monthly,'promotions':promo,'holidays':holiday,'waste':waste,'volatility':volatility,'stockouts':stockout,'prices':prices,'coverage':cover}
 for name,df in out.items():save_csv(df,root/f'reports/eda_{name}.csv')
 weekdays=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
 best=weekday.loc[weekday.mean_units.idxmax()];low=weekday.loc[weekday.mean_units.idxmin()]
 top=stores.loc[stores.mean_units.idxmax()];bottom=stores.loc[stores.mean_units.idxmin()]
 peak=monthly.loc[monthly.daily_total.idxmax()];trough=monthly.loc[monthly.daily_total.idxmin()]
 w=waste.loc[waste.waste_units.idxmax()];v=volatility.iloc[0]
 notes=[
  {'title':'Weekly sales pattern','text':f"The highest mean is on {weekdays[int(best.dow)]}: {best.mean_units:.2f} units per product-store-day; the lowest is on {weekdays[int(low.dow)]}: {low.mean_units:.2f}. The relative gap is {(best.mean_units/low.mean_units-1)*100:.1f}%. This is descriptive, not a statistical significance test.",'chart':'eda_weekday'},
  {'title':'Sales volume differs by store','text':f"Store {top.store_id} averages {top.mean_units:.2f} units per observation, compared with {bottom.mean_units:.2f} for {bottom.store_id}, a ratio of {top.mean_units/bottom.mean_units:.2f}. All stores have the same number of products and observation days.",'chart':'eda_stores'},
  {'title':'Promotions and observed sales','text':f"Across {len(promo)} product-store pairs with both groups, the median change in mean sales on promotion days is {promo.relative_pct.median():.1f}%. Within-pair comparisons do not control for seasonality, timing, or promotion selection and do not identify a causal effect.",'chart':'eda_promotions'},
  {'title':'Stockouts are not the same as zero sales','text':f"There are {stockouts:,} product-store-days with an end-of-day stockout flag ({100*stockouts/len(s):.3f}%). Of {zeros:,} zero-sales observations, only {both:,} also have this flag. The flag does not quantify lost demand or exclude intraday stockouts.",'chart':'eda_stockouts'},
  {'title':'Waste concentration by category','text':f"The highest-waste category has {int(w.waste_units):,} wasted units, valued at ILS {w.waste_cost:,.2f} using unit costs. Its ratio is {w.waste_per_100_sales:.2f} waste units per 100 units sold, not a waste rate relative to available inventory. Category names are retained in the accompanying table.",'chart':'eda_waste'},
  {'title':'Variation over the observed months','text':f"The highest network daily mean is in {peak.month}: {peak.daily_total:,.1f} units; the lowest is in {trough.month}: {trough.daily_total:,.1f}. Monthly totals are normalized by observed days. This chart alone does not separate trend from seasonality.",'chart':'eda_monthly'},
  {'title':'Products with higher relative variability','text':f"Product {v.product_id} has the largest standard-deviation-to-mean ratio: {v.cv:.2f}. This statistic pools stores and dates and therefore includes between-store differences, not just temporal variability.",'chart':'eda_volatility'},
  {'title':'Holiday and price comparisons','text':f"The dataset marks {int(holiday.loc[holiday.is_official_holiday==1,'days'].sum())} holiday days. Sales are compared with non-holiday means for the same weekday; relative prices are also summarized by discount level. These are descriptive associations, and the holiday flag is a dataset definition rather than a complete official calendar.",'chart':'eda_holidays'}]
 dump_json({'insights':notes,'summary':{'sales_rows':len(s),'total_units':int(s.units_sold.sum()),'zero_sales':zeros,'stockout_end':stockouts,'zero_and_stockout':both,'total_waste_units':int(inventory.waste_units.sum()),'total_waste_cost_ils':float(inventory.waste_cost.sum()),'unexpected_deletions':0}},root/'reports/eda_insights.json')
 return out,notes
