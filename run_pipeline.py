"""Reproducible pipeline: data -> validation -> SQL -> EDA -> forecasts -> inventory -> simulation."""
from pathlib import Path
import argparse,sys,time,platform,importlib.metadata,datetime,json,shutil
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from stockwise.data import load_data,save_csv,dump_json,source_manifest
from stockwise.quality import check_quality
from stockwise.eda import run_eda
from stockwise.database import create_database
from stockwise.forecast import run_forecasting
from stockwise.inventory import produce_recommendations,simulate,plan_order

def main():
 parser=argparse.ArgumentParser(description='StockWise initial implementation')
 parser.add_argument('--rebuild-db',action='store_true',help='Back up the existing local database and rebuild it')
 parser.add_argument('--skip-charts',action='store_true',help='Skip chart generation')
 args=parser.parse_args();start=time.perf_counter()
 for name in ['reports','reports/figures','models','outputs','database']:(ROOT/name).mkdir(parents=True,exist_ok=True)
 print('Read data and run quality checks',flush=True);tables=load_data(ROOT);q=check_quality(tables);save_csv(q,ROOT/'reports/data_quality.csv')
 if q['status'].eq('failed').any():raise SystemExit('Structural validation failed. No forecasts or recommendations were produced; see the quality report.')
 dump_json(source_manifest(ROOT),ROOT/'reports/source_manifest.json')
 db=ROOT/'database/stockwise.db'
 if db.exists():
  if args.rebuild_db:
   stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S');shutil.move(str(db),str(db.with_suffix('.'+stamp+'.bak')))
  else:print('Existing local database preserved; use --rebuild-db to rebuild',flush=True)
 if not db.exists():create_database(tables,ROOT)
 run_eda(tables,ROOT)
 results=run_forecasting(tables,ROOT)
 print('Forecasting finished; calculate purchase recommendations',flush=True)
 produce_recommendations(tables,results,ROOT)
 print('Recommendations finished; run simulation',flush=True)
 simulate(tables,results,ROOT)
 print('Simulation finished',flush=True)
 import numpy as np,pandas as pd
 scenarios=[]
 for name,hand,order in [('Low stock - test fixture',0,0),('Sufficient stock - test fixture',1000,0),('In-transit order - test fixture',0,300)]:
  scenarios.append({'scenario_he':name,'synthetic_test_fixture':True,'on_hand':hand,'on_order':order,'mean_forecast':10,'pack_size':6,**plan_order(np.full(61,10.),hand,order,3,1,3,6)})
 save_csv(pd.DataFrame(scenarios),ROOT/'outputs/demo_scenarios.csv')
 if not args.skip_charts:
  from stockwise.charts import make_charts
  make_charts(ROOT)
 versions={n:importlib.metadata.version(n) for n in ['numpy','pandas','scikit-learn','lightgbm','xgboost','SQLAlchemy','matplotlib','pytest']}
 dump_json({'run_time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'python':platform.python_version(),'platform':platform.platform(),'versions':versions,'seed':42,'seconds':round(time.perf_counter()-start,2),'selected_model':results['selected'],'holdout_labels_used':False,'source':'Supervisor-provided simulation dataset; not real business transactions','executed_database':'SQLite','sql_server_executed':False,'ui':'Local HTML/CSS/JavaScript interface with a Python server; not Streamlit','forecast_origin':'2026-08-31','forecast_horizon_days':61},ROOT/'reports/experiment_metadata.json')
 print('Pipeline completed. Results are in reports and outputs. Review the in-transit reconciliation warning.',flush=True)
if __name__=='__main__':main()
