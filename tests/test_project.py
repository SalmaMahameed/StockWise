"""Reproducible tests for data, leakage prevention, forecasts, inventory, and authenticated HTTP."""
import sys,json,sqlite3,threading,urllib.request,urllib.error
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from stockwise.data import load_data,KEYS
from stockwise.features import FeatureSpace,FEATURES,baseline,recursive
from stockwise.forecast import scores
from stockwise.inventory import plan_order,open_orders
from stockwise.webdata import DashboardData
from run_dashboard import create_server

@pytest.fixture(scope='module')
def tables():return load_data(ROOT)
@pytest.fixture(scope='module')
def space(tables):return FeatureSpace(tables)

def test_source_grid(tables):
 assert len(tables['sales'])==233760
 assert tables['sales'].groupby(['store_id','product_id']).size().eq(974).all()

def test_keys_unique(tables):
 assert all(not tables[n].duplicated(k).any() for n,k in KEYS.items())

def test_quality_report():
 q=DashboardData(ROOT).quality
 # Support the original supplied package and regenerated English reports.
 assert not q['status'].isin(['failed', '\u05e0\u05db\u05e9\u05dc']).any();assert len(q)==107

def test_inventory_balance(tables):
 d=tables['inventory'];assert (d.closing_stock_units==d.opening_stock_units+d.received_units-d.waste_units-d.sold_units+d.returned_units).all()

def test_expected_missing_labels(tables):assert tables['holdout'].predicted_units_sold.isna().all()

def test_no_holdout_training_data(tables):assert tables['sales'].date.max()==pd.Timestamp('2026-08-31')

def test_seasonal_baseline_repeats():
 h=np.arange(70).reshape(35,2);p=baseline(h,61);np.testing.assert_equal(p[:7],h[-7:]);np.testing.assert_equal(p[7:14],h[-7:]);assert p.shape==(61,2)

def test_weekday_average():
 h=np.arange(35.)[:,None];p=baseline(h,61,'weekday_mean4');assert p[0,0]==np.mean(h[[-7,-14,-21,-28]])

def test_metrics_example():
 s=scores([10,20],[12,17]);assert s['MAE']==2.5;assert abs(s['WAPE']-100*5/30)<1e-12;assert s['Bias']==-.5

def test_wape_zero_denominator():assert scores([0,0],[1,0])['WAPE'] is None

def test_current_day_not_in_features(space):
 h=space.history('2026-02-28');x=space.one_day('2026-03-01',h)
 np.testing.assert_allclose(x[:,FEATURES.index('lag7')],h[-7]);np.testing.assert_allclose(x[:,FEATURES.index('mean28')],h[-28:].mean(axis=0),rtol=1e-6)

def test_recursive_future_truth_invariance(space):
 class Dummy:
  def predict(self,X):return X['mean28'].to_numpy()
 before=recursive(space,Dummy(),'2026-02-28',61)
 mask=space.dates>pd.Timestamp('2026-02-28');backup=space.y[mask].copy()
 try:
  space.y[mask]=999999
  after=recursive(space,Dummy(),'2026-02-28',61)
  np.testing.assert_array_equal(before,after)
 finally:space.y[mask]=backup

def test_no_leaky_feature_names():
 assert not set(FEATURES)&{'units_sold','revenue_ils','closing_stock_units','stockout_end_flag','actual_delivery_date','demand_multiplier'}

def test_prediction_schema(tables):
 p=pd.read_csv(ROOT/'outputs/holdout_predictions.csv',parse_dates=['date']);assert p.columns.tolist()==tables['holdout'].columns.tolist();assert len(p)==14640
 pd.testing.assert_frame_equal(p[['date','store_id','product_id']],tables['holdout'][['date','store_id','product_id']],check_dtype=False)

def test_prediction_values():
 p=pd.read_csv(ROOT/'outputs/holdout_predictions.csv');assert np.isfinite(p.predicted_units_sold).all();assert p.predicted_units_sold.ge(0).all()

def test_model_selection_frozen():
 d=json.loads((ROOT/'reports/model_selection.json').read_text());assert d['selected_model']==min(d['scores'],key=d['scores'].get);assert d['third_fold_used_for_selection'] is False

def test_validation_coverage():
 d=pd.read_csv(ROOT/'outputs/validation_predictions.csv');assert d.groupby(['fold','model']).size().eq(14640).all();assert d.fold.nunique()==3

def test_order_pack_rounding():
 r=plan_order(np.full(61,10.),0,0,3,0,1,6);assert r['recommended_units']>0;assert r['recommended_units']%6==0

def test_no_unnecessary_order():assert plan_order(np.full(61,10.),1000,0,3,0,1,6)['recommended_units']==0

def test_pipeline_reduces_order():
 a=plan_order(np.full(61,10.),0,0,3,0,1,6);b=plan_order(np.full(61,10.),0,25,3,0,1,6);assert b['recommended_units']<=a['recommended_units']

def test_order_invalid_input():
 with pytest.raises(ValueError):plan_order(np.full(61,10.),-1,0,3,0,1,6)

def test_order_short_forecast():
 with pytest.raises(ValueError):plan_order(np.full(3,10.),0,0,3,0,1,6)

def test_recommendations_complete():
 d=pd.read_csv(ROOT/'outputs/recommendations.csv');assert len(d)==240;assert (d.recommended_units%d.order_pack_size==0).all();assert d.reason_he.notna().all()

def test_pending_no_future_arrival(tables):assert 'actual_delivery_date' not in open_orders(tables,'2026-07-01').columns

def test_sqlite_integrity():
 with sqlite3.connect(ROOT/'database/stockwise.db') as c:
  assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok';assert c.execute('PRAGMA foreign_key_check').fetchall()==[];assert c.execute('SELECT COUNT(*) FROM sales').fetchone()[0]==233760

def test_sqlserver_schema_present():
 text=(ROOT/'database/schema_sqlserver.sql').read_text(encoding='utf-8-sig');assert 'PRIMARY KEY' in text and 'FOREIGN KEY' in text and 'CREATE INDEX' in text

def test_simulation_components():
 d=pd.read_csv(ROOT/'reports/simulation_results.csv');np.testing.assert_allclose(d.operating_cost_proxy,d.holding_cost+d.ordering_cost+d.waste_cost+d.lost_margin_proxy);np.testing.assert_allclose(d.served_units+d.unfilled_units,d.demand_proxy_units)

def test_dashboard_data_filters():
 d=DashboardData(ROOT);r=d.inventory('S001','P001');assert len(r)==1;assert len(d.forecast('S001','P001')['forecast'])==61

def test_dashboard_rejects_unknown_identifier():
 with pytest.raises(ValueError):DashboardData(ROOT).inventory("' OR 1=1 --",'P001')

def test_http_end_to_end(tmp_path):
 server=create_server(0,ROOT,auth_path=tmp_path/'users.db');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 base=f'http://127.0.0.1:{server.server_port}'
 server.auth_store.register('HTTP Test', 'http@example.test', 'Temporary test passphrase 47!', 'Temporary test passphrase 47!')
 token,_=server.auth_store.login('http@example.test','Temporary test passphrase 47!')
 opener=urllib.request.build_opener()
 opener.addheaders=[('Cookie', f'stockwise_session_{server.server_port}={token}')]
 try:
  for path in ['/','/api/meta','/api/inventory?store=S001&product=P001','/api/forecast?store=S001&product=P001','/api/performance','/api/export?store=S001']:
   with opener.open(base+path) as r:assert r.status==200 and len(r.read())>0
  with pytest.raises(urllib.error.HTTPError) as e:opener.open(base+'/api/inventory?store=missing')
  assert e.value.code==400
 finally:server.shutdown();server.server_close();thread.join(timeout=3)


def test_inconsistent_pipeline_blocks_recommendations():
 d=pd.read_csv(ROOT/'outputs/recommendations.csv')
 bad=d[d.in_transit_units.ne(d.pending_orders_units)]
 assert len(bad)==22;assert bad.recommended_units.eq(0).all();assert bad.reason_he.fillna('').str.len().gt(0).all()

def test_simulation_excludes_inconsistent_initial_state():
 d=json.loads((ROOT/'reports/simulation_assumptions.json').read_text());assert d['included_series']==217 and d['excluded_inconsistent_series']==23
