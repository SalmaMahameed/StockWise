"""Create charts with English labels and bidirectional support for source names."""
from pathlib import Path
import ctypes,ctypes.util
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def rtl(text):
 text=str(text)
 try:
  from bidi.algorithm import get_display
  return get_display(text)
 except ImportError:
  name=ctypes.util.find_library('fribidi')
  if name:
   lib=ctypes.CDLL(name);fn=lib.fribidi_log2vis
   fn.argtypes=[ctypes.POINTER(ctypes.c_uint32),ctypes.c_int,ctypes.POINTER(ctypes.c_uint32),ctypes.POINTER(ctypes.c_uint32),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p];fn.restype=ctypes.c_int
   inp=(ctypes.c_uint32*len(text))(*map(ord,text));out=(ctypes.c_uint32*len(text))();base=ctypes.c_uint32(0x40)
   fn(inp,len(text),ctypes.byref(base),out,None,None,None)
   return ''.join(chr(c) for c in out)
  # Install python-bidi for correct bidirectional source labels when fribidi is unavailable.
  return text[::-1] if all(not('A'<=c<='z' or c.isdigit()) for c in text) else text

def make_charts(root):
 root=Path(root);out=root/'reports/figures';out.mkdir(parents=True,exist_ok=True)
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.unicode_minus':False})
 def load(n):return pd.read_csv(root/f'reports/{n}.csv')
 def finish(fig,ax,name,title,ylabel):
  ax.set_title(rtl(title),fontsize=15,pad=16);ax.set_ylabel(rtl(ylabel));ax.grid(axis='y',alpha=.22);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(out/(name+'.png'),dpi=190,bbox_inches='tight');plt.close(fig)
 d=load('eda_weekday').set_index('dow').loc[[6,0,1,2,3,4,5]];fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl(x) for x in ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']],d.mean_units);finish(fig,ax,'eda_weekday','Average sales by weekday','Units per product-store-day')
 d=load('eda_stores');fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl(x) for x in d.city_he],d.mean_units);finish(fig,ax,'eda_stores','Sales volume by store','Units per observation')
 d=load('eda_promotions');fig,ax=plt.subplots(figsize=(9,4));ax.hist(d.relative_pct,bins=15);ax.set_xlabel(rtl('Relative change in mean sales (%)'));finish(fig,ax,'eda_promotions','Promotions: descriptive within-pair comparison','Product-store pairs')
 d=load('eda_stockouts');fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl(x) for x in d.category_he],d.stockout_rate*100);ax.tick_params(axis='x',labelrotation=20);finish(fig,ax,'eda_stockouts','End-of-day stockout flags by category','Flagged observations (%)')
 d=load('eda_waste').sort_values('waste_units',ascending=False);fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl(x) for x in d.category_he],d.waste_units);ax.tick_params(axis='x',labelrotation=20);finish(fig,ax,'eda_waste','Total waste by category','Waste units')
 d=load('eda_monthly');fig,ax=plt.subplots(figsize=(9,4));ax.plot(range(len(d)),d.daily_total,marker='o',markersize=3);ticks=range(0,len(d),3);ax.set_xticks(list(ticks),d.month.iloc[list(ticks)],rotation=35);finish(fig,ax,'eda_monthly','Monthly sales normalized by observed days','Network units per day')
 d=load('eda_volatility').head(8);fig,ax=plt.subplots(figsize=(9,4));ax.barh([rtl(x) for x in d.product_name_he],d.cv);ax.invert_yaxis();ax.set_xlabel(rtl('Standard deviation / mean'));finish(fig,ax,'eda_volatility','Eight products with high relative variability','Product')
 d=load('eda_holidays');fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl('No holiday flag' if v==0 else 'Holiday flag') for v in d.is_official_holiday],d.relative_to_weekday);finish(fig,ax,'eda_holidays','Holiday sales relative to matched weekdays','Ratio to non-holiday weekday mean')
 d=load('eda_prices');fig,ax=plt.subplots(figsize=(9,4));ax.plot(d.discount_percent,d.mean_units,marker='o');ax.set_xlabel(rtl('Discount (%)'));finish(fig,ax,'eda_prices','Price and promotion: descriptive association','Mean sales per observation')
 d=load('validation_metrics');fig,ax=plt.subplots(figsize=(9,4.3));x=np.arange(3);names={'seasonal_naive':'Seasonal naive','weekday_mean4':'Four-week weekday mean','lightgbm':'LightGBM','xgboost':'XGBoost'}
 for j,(m,label) in enumerate(names.items()):ax.bar(x+(j-1.5)*.19,d[d.model==m].sort_values('fold').WAPE,.19,label=rtl(label))
 ax.set_xticks(x,[rtl('Fold 1'),rtl('Fold 2'),rtl('Fold 3')]);ax.legend(fontsize=9,ncol=2);finish(fig,ax,'models_wape','Chronological validation: model comparison','WAPE (%)')
 d=load('metrics_by_horizon');d=d[d.fold==3];fig,ax=plt.subplots(figsize=(9,4))
 for m,label in names.items():
  g=d[d.model==m];ax.plot(g.horizon_block,g.WAPE,marker='o',label=rtl(label))
 ax.set_xlabel(rtl('Weekly horizon block'));ax.legend(fontsize=9,ncol=2);finish(fig,ax,'forecast_horizon','Error by forecast horizon in fold 3','Forecast error (%)')
 d=pd.read_csv(root/'outputs/validation_predictions.csv',parse_dates=['date']);g=d[(d.fold==3)&(d.store_id=='S001')&(d.product_id=='P001')&(d.model=='lightgbm')];fig,ax=plt.subplots(figsize=(9,4));ax.plot(g.date,g.actual,label=rtl('Observed sales'));ax.plot(g.date,g.prediction,linestyle='--',label=rtl('Forecast'));ax.tick_params(axis='x',labelrotation=25);ax.legend();finish(fig,ax,'forecast_example','Validation example: product P001 at store S001','Units per day')
 d=load('simulation_results');fig,ax=plt.subplots(figsize=(9,4));ax.bar([rtl('Trailing-mean policy'),rtl('Forecast-based policy')],d.operating_cost_proxy);finish(fig,ax,'simulation_cost','Operating cost in a simplified simulation','Scenario ILS - not proven business savings')
 return sorted(out.glob('*.png'))
