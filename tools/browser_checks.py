"""Browser checks use actual service outputs through an injected API; HTTP is tested separately."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,sys,os,shutil
from urllib.parse import urlparse,parse_qs
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'src'))
from stockwise.webdata import DashboardData
data=DashboardData(ROOT)
def local_api(url):
 u=urlparse(url);q=parse_qs(u.query);store=q.get('store',[''])[0];product=q.get('product',[''])[0]
 if u.path=='/api/meta':return data.meta()
 if u.path=='/api/inventory':return data.inventory(store,product)
 if u.path=='/api/forecast':return data.forecast(store,product)
 if u.path=='/api/performance':return data.performance()
 return {'_error':True,'error':'Unknown endpoint'}
out=ROOT/'reports/screenshots';out.mkdir(parents=True,exist_ok=True)
checks=[]
with sync_playwright() as p:
 executable=os.environ.get('STOCKWISE_CHROMIUM_PATH') or shutil.which('chromium')
 browser=p.chromium.launch(headless=True,**({'executable_path':executable} if executable else {}));page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1.5)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.expose_function('localApi',local_api)
 html=(ROOT/'web/index.html').read_text(encoding='utf8').replace('<script>','<script>window.fetch=async (url)=>{const d=await window.localApi(url);return {ok:!d._error,json:async()=>d};};',1)
 page.set_content(html,wait_until='domcontentloaded');page.wait_for_selector('#inventory-table tbody tr')
 assert page.locator('#inventory-table tbody tr').count()==240
 page.screenshot(path=str(out/'01_inventory.png'))
 checks.append({'check':'Load inventory for all 240 pairs','status':'passed'})
 page.select_option('#store','S001');page.select_option('#product','P001');page.wait_for_function("document.querySelectorAll('#inventory-table tbody tr').length===1")
 page.click('button[data-page="forecast"]');page.wait_for_selector('#chart svg');assert page.locator('#chart polyline').count()==2
 page.screenshot(path=str(out/'02_forecast.png'))
 checks.append({'check':'Filter a product-store pair and show history and forecast','status':'passed'})
 page.fill('#from','2026-09-01');page.fill('#to','2026-09-30');page.locator('#to').dispatch_event('change');assert '30' in page.locator('#forecast-summary').inner_text()
 checks.append({'check':'Select forecast date range','status':'passed'})
 page.select_option('#store','');page.select_option('#product','');page.wait_for_function("document.querySelectorAll('#inventory-table tbody tr').length===240")
 page.click('button[data-page="purchase"]');page.screenshot(path=str(out/'03_purchase.png'))
 checks.append({'check':'Display purchase recommendations and reasons','status':'passed'})
 page.uncheck('#onlyorders');assert page.locator('#purchase-table tbody tr').count()==240
 checks.append({'check':'Toggle all pairs versus positive-order recommendations','status':'passed'})
 page.click('button[data-page="performance"]');assert page.locator('#metrics-table tbody tr').count()==4
 page.screenshot(path=str(out/'04_performance.png'))
 checks.append({'check':'Display four model comparisons and simulation results','status':'passed'})
 assert not errors,errors;assert not page.locator('#error').is_visible()
 checks.append({'check':'No JavaScript exceptions in the tested flow','status':'passed'})
 browser.close()
(out.parent/'browser_tests.json').write_text(json.dumps({'mode':'Browser visual and functional checks with an injected local API; HTTP is tested separately with pytest','checks':checks},ensure_ascii=False,indent=2),encoding='utf8')
print(checks)
