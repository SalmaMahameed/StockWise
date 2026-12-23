"""Read-only dashboard service; no database writes or free-form SQL inputs."""
from pathlib import Path
import json
import sqlite3
import pandas as pd

class DashboardData:
 def __init__(self,root):
  self.root=Path(root)
  self.recommendations=pd.read_csv(root/'outputs/recommendations.csv',encoding='utf-8-sig').fillna('')
  self.predictions=pd.read_csv(root/'outputs/holdout_predictions.csv',encoding='utf-8-sig')
  self.metrics=pd.read_csv(root/'reports/validation_metrics.csv',encoding='utf-8-sig')
  self.quality=pd.read_csv(root/'reports/data_quality.csv',encoding='utf-8-sig')
  # Older demonstration packages used translated column headers.
  if 'status' not in self.quality.columns and len(self.quality.columns)==4:
   self.quality.columns=['check','exceptions','status','details']
  self.simulation=pd.read_csv(root/'reports/simulation_results.csv',encoding='utf-8-sig')
  self.insights=json.loads((root/'reports/eda_insights.json').read_text(encoding='utf8'))
  self.selected=json.loads((root/'reports/model_selection.json').read_text(encoding='utf8'))['selected_model']
  self.stores=sorted(self.recommendations.store_id.unique())
  self.products=sorted(self.recommendations.product_id.unique())
 def validate(self,store,product):
  if store and store not in self.stores:raise ValueError('Unknown store')
  if product and product not in self.products:raise ValueError('Unknown product')
 def inventory(self,store='',product=''):
  self.validate(store,product);d=self.recommendations
  if store:d=d[d.store_id==store]
  if product:d=d[d.product_id==product]
  return d.to_dict('records')
 def forecast(self,store,product):
  self.validate(store,product)
  if not store or not product:raise ValueError('Select both a product and a store')
  database=(self.root/'database/stockwise.db').resolve().as_uri()+'?mode=ro'
  with sqlite3.connect(database,uri=True) as conn:
   history=pd.read_sql_query('SELECT date, units_sold FROM sales WHERE store_id=? AND product_id=? AND date >= ? ORDER BY date',conn,params=(store,product,'2026-06-01'))
  p=self.predictions[(self.predictions.store_id==store)&(self.predictions.product_id==product)]
  return {'history':history.to_dict('records'),'forecast':p[['date','predicted_units_sold']].to_dict('records'),'as_of':'2026-08-31','model':self.selected}
 def meta(self):
  stores=self.recommendations[['store_id','city_he']].drop_duplicates().to_dict('records')
  products=self.recommendations[['product_id','product_name_he']].drop_duplicates().to_dict('records')
  return {'stores':stores,'products':products,'model':self.selected,'as_of':'2026-08-31','decision_date':'2026-09-01'}
 def performance(self):
  return {'metrics':self.metrics.to_dict('records'),'quality':self.quality.to_dict('records'),'simulation':self.simulation.to_dict('records'),'insights':self.insights['insights']}
