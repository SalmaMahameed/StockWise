"""Read source data without modifying it and define dataset relationships."""
from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FILES = {
 'suppliers':'suppliers.csv', 'stores':'stores.csv', 'products':'products.csv',
 'calendar':'calendar.csv','promotions':'promotions.csv',
 'sales':'train_sales_until_2026_08_31.csv',
 'inventory':'student_inventory_history.csv',
 'orders':'student_purchase_orders_history.csv',
 'order_lines':'student_purchase_order_lines_history.csv',
 'movements':'student_inventory_movements_history.csv',
 'holdout':'holdout_prediction_template.csv'}
KEYS = {'suppliers':['supplier_id'],'stores':['store_id'],'products':['product_id'],
 'calendar':['date'],'promotions':['promotion_id'],'sales':['date','store_id','product_id'],
 'inventory':['date','store_id','product_id'],'orders':['purchase_order_id'],
 'order_lines':['line_id'],'movements':['movement_id'], 'holdout':['date','store_id','product_id']}
FKS = [
 ('products','primary_supplier_id','suppliers','supplier_id'),
 ('promotions','product_id','products','product_id'),
 ('orders','store_id','stores','store_id'),('orders','supplier_id','suppliers','supplier_id'),
 ('order_lines','purchase_order_id','orders','purchase_order_id'),
 ('order_lines','product_id','products','product_id')]
for t in ['sales','inventory','movements','holdout']:
 FKS.extend([(t,'store_id','stores','store_id'),(t,'product_id','products','product_id'),(t,'date','calendar','date')])

def load_data(root: Path = ROOT) -> dict[str,pd.DataFrame]:
 tables={}
 for name,filename in FILES.items():
  path=root/'data/raw'/filename
  if not path.exists(): raise FileNotFoundError(f'Missing source file: {path}')
  df=pd.read_csv(path,encoding='utf-8-sig')
  for col in df.columns:
   if col=='date' or col.endswith('_date'): df[col]=pd.to_datetime(df[col],errors='raise')
  tables[name]=df
 return tables

def dump_json(obj,path:Path):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str,allow_nan=False),encoding='utf8')

def save_csv(df,path:Path):
 path.parent.mkdir(parents=True,exist_ok=True)
 df.to_csv(path,index=False,encoding='utf-8-sig',float_format='%.8f')

def source_manifest(root:Path=ROOT):
 return [{'file':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted((root/'data/raw').iterdir()) if p.is_file()]
