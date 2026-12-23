"""Features available at the forecast origin; future actual sales are never inputs."""
import numpy as np
import pandas as pd

STATIC=['store_code','product_code','category_code','dow','month','dayofyear_sin','dayofyear_cos','time_index','holiday','friday','saturday','planned_discount','planned_price','list_price','shelf_life','perishable']
DYNAMIC=['lag1','lag7','lag14','lag28','mean7','mean28','std28','weekday_mean4']
FEATURES=STATIC+DYNAMIC
CATEGORICAL=['store_code','product_code','category_code','dow','month']

class FeatureSpace:
 def __init__(self,tables):
  self.stores=tables['stores'].sort_values('store_id').store_id.tolist()
  self.products=tables['products'].sort_values('product_id').product_id.tolist()
  self.pairs=pd.MultiIndex.from_product([self.stores,self.products],names=['store_id','product_id'])
  self.static=self.pairs.to_frame(index=False).merge(tables['products'],on='product_id',how='left',validate='many_to_one')
  cats=sorted(tables['products'].category_he.unique())
  self.static['category_code']=self.static.category_he.map({c:i for i,c in enumerate(cats)})
  self.static['store_code']=self.static.store_id.map({v:i for i,v in enumerate(self.stores)})
  self.static['product_code']=self.static.product_id.map({v:i for i,v in enumerate(self.products)})
  self.calendar=tables['calendar'].set_index('date')
  self.promotions=tables['promotions']
  self.sales=tables['sales'].pivot(index='date',columns=['store_id','product_id'],values='units_sold').reindex(columns=self.pairs).sort_index()
  if self.sales.isna().any().any():raise ValueError('The sales grid is incomplete; handle missing observations before training')
  self.y=self.sales.to_numpy(dtype=float)
  self.dates=self.sales.index
  self.exog_cache={}

 def exog(self,date):
  d=pd.Timestamp(date)
  if d in self.exog_cache:return self.exog_cache[d].copy()
  if d not in self.calendar.index:raise ValueError('Date is not present in the calendar')
  s=self.static;c=self.calendar.loc[d]
  promo=self.promotions[(self.promotions.start_date<=d)&(self.promotions.end_date>=d)].groupby('product_id').discount_percent.max()
  discount=s.product_id.map(promo).fillna(0).to_numpy(float)
  doy=d.dayofyear
  vals={
   'store_code':s.store_code.to_numpy(),'product_code':s.product_code.to_numpy(),'category_code':s.category_code.to_numpy(),
   'dow':np.full(len(s),d.dayofweek),'month':np.full(len(s),d.month),
   'dayofyear_sin':np.full(len(s),np.sin(2*np.pi*doy/365.25)),
   'dayofyear_cos':np.full(len(s),np.cos(2*np.pi*doy/365.25)),
   'time_index':np.full(len(s),(d-pd.Timestamp('2024-01-01')).days),
   'holiday':np.full(len(s),int(c.is_official_holiday)),
   'friday':np.full(len(s),int(c.is_friday)), 'saturday':np.full(len(s),int(c.is_saturday)),
   'planned_discount':discount,
   'planned_price':s.list_price_ils.to_numpy()*(1-discount/100),
   'list_price':s.list_price_ils.to_numpy(),'shelf_life':s.shelf_life_days.to_numpy(),'perishable':s.is_perishable.to_numpy()}
  arr=np.column_stack([vals[k] for k in STATIC]).astype(np.float32)
  self.exog_cache[d]=arr
  return arr.copy()

 def one_day(self,date,history):
  if len(history)<28: raise ValueError('At least 28 days of history are required')
  hist=np.asarray(history,dtype=float)
  if hist.ndim!=2 or hist.shape[1]!=len(self.pairs) or not np.isfinite(hist[-28:]).all():raise ValueError('History is missing or invalid')
  dyn=np.column_stack([hist[-1],hist[-7],hist[-14],hist[-28],hist[-7:].mean(axis=0),hist[-28:].mean(axis=0),hist[-28:].std(axis=0,ddof=0),hist[[-7,-14,-21,-28]].mean(axis=0)])
  return np.column_stack([self.exog(date),dyn]).astype(np.float32)

 def training(self,cutoff):
  end=self.dates.get_loc(pd.Timestamp(cutoff))+1
  if end<=28:raise ValueError('Training period is too short')
  X=np.concatenate([self.one_day(self.dates[i],self.y[:i]) for i in range(28,end)],axis=0)
  y=self.y[28:end].reshape(-1)
  return pd.DataFrame(X,columns=FEATURES),y

 def history(self,cutoff):
  return self.y[self.dates<=pd.Timestamp(cutoff)].copy()

def baseline(history:np.ndarray,horizon:int,kind:str='seasonal_naive')->np.ndarray:
 if horizon<1 or len(history)<28:raise ValueError('Insufficient history or nonpositive forecast horizon')
 if kind=='seasonal_naive':return np.array([history[-7+(h%7)] for h in range(horizon)])
 if kind=='weekday_mean4':
  return np.array([np.mean(history[[-7+(h%7),-14+(h%7),-21+(h%7),-28+(h%7)]],axis=0) for h in range(horizon)])
 raise ValueError('Unknown baseline model')

def recursive(space,model,cutoff,horizon=61):
 history=space.history(cutoff)
 out=[]
 for date in pd.date_range(pd.Timestamp(cutoff)+pd.Timedelta(days=1),periods=horizon):
  X=pd.DataFrame(space.one_day(date,history),columns=FEATURES)
  pred=np.maximum(np.asarray(model.predict(X),dtype=float),0)
  if not np.isfinite(pred).all():raise ValueError('The model produced a nonfinite forecast')
  out.append(pred)
  # After the cutoff, append predictions only, never future actual values.
  history=np.vstack([history,pred])
 return np.array(out)
