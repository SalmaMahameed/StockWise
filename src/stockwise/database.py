"""Relational schema for SQLite and SQL Server; never silently replace a database."""
from pathlib import Path
import datetime
import os
import pandas as pd
import sqlalchemy as sa
from sqlalchemy.schema import CreateTable,CreateIndex
from sqlalchemy.dialects import mssql
from .data import FILES,KEYS,FKS,save_csv,dump_json

ORDER=['suppliers','stores','products','calendar','promotions','sales','inventory','orders','order_lines','movements','holdout']

def build_schema(tables):
 meta=sa.MetaData()
 for name in ORDER:
  df=tables[name];cols=[]
  for col in df.columns:
   nullable=col in {'event_name_he','event_type','actual_delivery_date','predicted_units_sold'}
   if col=='date' or col.endswith('_date'):typ=sa.Date()
   elif col.endswith('_id'):typ=sa.String(30)
   elif pd.api.types.is_integer_dtype(df[col]):typ=sa.Integer()
   elif pd.api.types.is_numeric_dtype(df[col]):typ=sa.Float()
   else:typ=sa.Unicode(250)
   foreign=[sa.ForeignKey(f'{b}.{k}') for a,c,b,k in FKS if a==name and c==col]
   cols.append(sa.Column(col,typ,*foreign,primary_key=col in KEYS[name],nullable=nullable))
  constraints=[]
  if name in ['sales','inventory']:
   unitcols=['units_sold'] if name=='sales' else ['opening_stock_units','received_units','waste_units','sold_units','returned_units','closing_stock_units','in_transit_units']
   for c in unitcols:constraints.append(sa.CheckConstraint(f'[{c}] >= 0',name=f'ck_{name}_{c}'))
  if name=='inventory':constraints.append(sa.CheckConstraint('[closing_stock_units] = [opening_stock_units] + [received_units] - [waste_units] - [sold_units] + [returned_units]',name='ck_inventory_balance'))
  if name=='holdout':constraints.append(sa.CheckConstraint('[predicted_units_sold] IS NULL OR [predicted_units_sold] >= 0',name='ck_forecast_nonnegative'))
  table=sa.Table(name,meta,*cols,*constraints)
  if name in ['sales','inventory','movements']:sa.Index('ix_'+name+'_series_date',table.c.store_id,table.c.product_id,table.c.date)
 return meta

def create_database(tables,root,url=None):
 meta=build_schema(tables)
 ddl=['-- Schema generated from the source files. Use a dedicated empty database.\n-- The schema contains source tables; experiment versions are recorded in reports.\n']
 for name in ORDER:
  table=meta.tables[name];ddl.append(str(CreateTable(table).compile(dialect=mssql.dialect()))+';\nGO\n')
  for idx in table.indexes:ddl.append(str(CreateIndex(idx).compile(dialect=mssql.dialect()))+';\nGO\n')
 (root/'database/schema_sqlserver.sql').write_text('\n'.join(ddl),encoding='utf-8-sig')
 url=url or f"sqlite:///{(root/'database/stockwise.db').as_posix()}"
 engine=sa.create_engine(url)
 if engine.dialect.name=='sqlite':
  @sa.event.listens_for(engine,'connect')
  def fk_on(conn,record):conn.execute('PRAGMA foreign_keys=ON')
 existing=set(sa.inspect(engine).get_table_names())
 if existing.intersection(ORDER):raise ValueError('The target already contains project tables. Use an empty database; no automatic deletion is performed.')
 meta.create_all(engine)
 counts=[]
 with engine.begin() as conn:
  for name in ORDER:
   df=tables[name].copy()
   for c in df:
    if pd.api.types.is_datetime64_any_dtype(df[c]):df[c]=df[c].dt.date
   df=df.astype(object).where(pd.notna(df),None)
   records=df.to_dict('records')
   for i in range(0,len(records),1000):conn.execute(meta.tables[name].insert(),records[i:i+1000])
   n=conn.execute(sa.select(sa.func.count()).select_from(meta.tables[name])).scalar_one()
   counts.append({'table':name,'expected':len(df),'actual':n,'match':len(df)==n})
 save_csv(pd.DataFrame(counts),root/'reports/database_counts.csv')
 with engine.connect() as conn:
  fk_errors=conn.exec_driver_sql('PRAGMA foreign_key_check').fetchall() if engine.dialect.name=='sqlite' else []
 dump_json({'engine':engine.dialect.name,'tables':len(counts),'total_rows':sum(x['actual'] for x in counts),'foreign_key_violations':len(fk_errors),'sql_server_executed':engine.dialect.name=='mssql'},root/'reports/database_result.json')
 engine.dispose()
 return counts
