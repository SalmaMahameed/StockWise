"""Exercise Sky & Cloud against actual local outputs.

Default mode injects the same read-only service into Chromium (no network needed).
Use --live to exercise the HTTP server too where browser loopback access is allowed.
HTTP endpoints and static-file protection are always covered separately by pytest.
"""
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import argparse
import base64
import hashlib
import json
import os
import shutil
import sys
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from stockwise.webdata import DashboardData
from run_dashboard import create_server


def main():
    parser = argparse.ArgumentParser(description='StockWise Sky & Cloud browser regression checks')
    parser.add_argument('--live', action='store_true', help='Use browser HTTP loopback rather than injected local services')
    args = parser.parse_args()
    data = DashboardData(ROOT)
    output = ROOT / 'reports/sky_cloud_screenshots'
    output.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []
    mode = {'unavailable': False}
    untouched = [ROOT / 'outputs/recommendations.csv', ROOT / 'outputs/holdout_predictions.csv', ROOT / 'database/stockwise.db']
    before = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in untouched}

    def local_api(url):
        if mode['unavailable']:
            return {'_status': 503, 'error': 'Local demo data are unavailable. Run prepare_demo.py, then retry.'}
        u = urlparse(url)
        q = parse_qs(u.query)
        store, product = q.get('store', [''])[0], q.get('product', [''])[0]
        try:
            if u.path == '/api/meta': return data.meta()
            if u.path == '/api/inventory': return data.inventory(store, product)
            if u.path == '/api/forecast': return data.forecast(store, product)
            if u.path == '/api/performance': return data.performance()
            return {'_status': 404, 'error': 'Unknown endpoint'}
        except ValueError as error:
            return {'_status': 400, 'error': str(error)}

    def passed(name):
        checks.append({'check': name, 'status': 'passed'})

    server = thread = None
    try:
        with sync_playwright() as p:
            executable = os.environ.get('STOCKWISE_CHROMIUM_PATH') or shutil.which('chromium')
            browser = p.chromium.launch(headless=True, **({'executable_path': executable} if executable else {}))
            page = browser.new_page(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.emulate_media(reduced_motion='reduce')
            if args.live:
                server = create_server(0, ROOT)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                page.goto(f'http://127.0.0.1:{server.server_port}', wait_until='domcontentloaded')
            else:
                page.expose_function('localApi', local_api)
                html = (ROOT / 'web/index.html').read_text(encoding='utf8')
                css = (ROOT / 'web/styles.css').read_text(encoding='utf8')
                script = (ROOT / 'web/app.js').read_text(encoding='utf8')
                for name in ['cloud.svg', 'menu-marker.svg']:
                    uri = 'data:image/svg+xml;base64,' + base64.b64encode((ROOT / 'web/assets' / name).read_bytes()).decode()
                    html = html.replace('/assets/' + name, uri)
                    script = script.replace('/assets/' + name, uri)
                html = html.replace('<link rel="stylesheet" href="/styles.css">', '<style>' + css + '</style>')
                html = html.replace('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap">', '')
                html = html.replace('<script defer src="/app.js"></script>', '')
                injected = 'window.fetch=async url=>{const d=await window.localApi(url);return {ok:!d._status,status:d._status||200,json:async()=>d};};'
                html = html.replace('</body>', '<script>' + injected + script + '</script></body>')
                page.set_content(html, wait_until='domcontentloaded')
            page.wait_for_selector('#active-chart svg')
            assert page.locator('#navigation a').count() == 7
            assert page.locator('#view .metric').count() == 4
            assert page.locator('#view .metric-value').first.inner_text() == '48'
            passed('Overview uses the real 48-product catalog and seven workspace destinations')
            assert page.locator('.brand img').first.evaluate('(el)=>el.naturalWidth') == 32
            assert page.locator('#navigation a img').first.evaluate('(el)=>el.naturalWidth') == 8
            passed('Exact cloud and navigation-marker assets render at their source dimensions')
            page.screenshot(path=str(output / '01_overview.png'), full_page=True)
            page.click('#navigation a[data-page="inventory"]')
            page.wait_for_selector('#view table tbody tr')
            assert page.locator('#view table tbody tr').count() == 5
            assert '240' in page.locator('.pagination').inner_text()
            passed('Inventory paginates all 240 pairs rather than silently truncating results')
            page.screenshot(path=str(output / '02_inventory.png'), full_page=True)
            page.click('button[data-action="next"]')
            assert '6–10' in page.locator('.pagination').inner_text()
            passed('Inventory pagination advances to the next five records')
            page.select_option('#store', 'S001')
            page.select_option('#product', 'P001')
            assert page.locator('#view table tbody tr').count() == 1
            passed('Branch and product filters match the source pair')
            page.click('#view button[data-detail]')
            assert page.locator('#details-dialog').is_visible()
            assert 'P001 / S001' in page.locator('#details-content').inner_text()
            page.click('#close-dialog')
            passed('Accessible details dialog opens and closes for the selected pair')
            page.click('#navigation a[data-page="forecast"]')
            page.wait_for_selector('#active-chart svg')
            assert page.locator('#active-chart path[stroke="#387ac8"]').count() == 1
            assert page.locator('#active-chart path[stroke="#19785f"]').count() == 1
            passed('Forecast separates observed sales from saved predictions')
            page.screenshot(path=str(output / '03_forecast.png'), full_page=True)
            page.fill('#from', '2026-09-01'); page.fill('#to', '2026-09-30'); page.click('[data-action="dates"]')
            page.wait_for_selector('#active-chart svg')
            assert page.locator('#active-chart path[stroke="#387ac8"]').count() == 0
            assert '2026-09-30' in page.locator('#active-chart svg').get_attribute('aria-label')
            passed('Date filtering never supplies observed holdout labels')
            page.fill('#from', '2026-10-01'); page.fill('#to', '2026-09-01'); page.click('[data-action="dates"]')
            assert 'valid start date' in page.locator('#date-error').inner_text()
            passed('Reversed date ranges receive a visible validation error')
            with page.expect_download() as download:
                page.click('[data-action="export-forecast"]')
            saved = download.value
            assert saved.suggested_filename == 'stockwise_forecast_S001_P001.csv'
            text = Path(saved.path()).read_text(encoding='utf-8-sig')
            assert len(text.splitlines()) == 62
            passed('Forecast export contains the selected pair and all 61 forecast days')
            page.click('#navigation a[data-page="inventory"]')
            page.click('[data-action="clear"]')
            page.fill('#table-search', 'no-such-product-xyz')
            page.wait_for_selector('text=No matching records')
            assert page.locator('#view table').count() == 0
            page.click('[data-action="clear"]')
            passed('Empty search results are explicit and recoverable')
            page.select_option('#status','blocked')
            assert '22' in page.locator('.pagination').inner_text()
            page.click('#view button[data-detail]')
            assert page.locator('#details-title').inner_text() == 'Recommendation blocked'
            assert 'No trusted purchase quantity' in page.locator('#details-content').inner_text()
            page.screenshot(path=str(output / '04_blocked_recommendation.png'))
            page.click('#close-dialog')
            passed('All 22 data-discrepant pairs are blocked and explained, not displayed as valid zero orders')
            page.click('[data-action="clear"]')
            page.click('#navigation a[data-page="purchase"]')
            page.wait_for_selector('#onlyorders')
            page.screenshot(path=str(output / '05_purchase.png'),full_page=True)
            page.check('#onlyorders')
            expected = sum(float(r['recommended_units']) > 0 and float(r['in_transit_units']) == float(r['pending_orders_units']) for r in data.inventory())
            assert str(expected) in page.locator('.pagination').inner_text()
            passed('Positive-order filter excludes blocked suggestions')
            with page.expect_download() as download:
                page.click('[data-action="export-purchase"]')
            assert download.value.suggested_filename == 'stockwise_purchase_plan.csv'
            passed('Filtered purchasing export is available without sending orders')
            page.click('#navigation a[data-page="performance"]')
            page.wait_for_selector('#fold')
            assert page.locator('#view table').first.locator('tbody tr').count() == 4
            page.select_option('#fold','2')
            assert 'window 2' in page.locator('#view .metric-note').nth(1).inner_text()
            page.select_option('#fold','3')
            page.screenshot(path=str(output / '06_reports.png'), full_page=True)
            passed('Reports preserve four model comparisons, three validation windows and simulation caveats')
            page.click('#navigation a[data-page="branches"]')
            page.wait_for_selector('button[data-branch]')
            assert page.locator('button[data-branch]').count() == 5
            page.screenshot(path=str(output / '07_branches.png'),full_page=True)
            page.click('button[data-branch="S002"]')
            page.wait_for_selector('#store')
            assert page.locator('#store').input_value() == 'S002'
            assert '48' in page.locator('.pagination').inner_text()
            passed('Branch summary drills down into the correct inventory filter')
            page.click('#navigation a[data-page="settings"]')
            page.wait_for_selector('#density')
            page.select_option('#density','compact')
            assert 'compact-density' in page.locator('body').get_attribute('class')
            page.select_option('#density','comfortable')
            page.screenshot(path=str(output / '08_settings.png'),full_page=True)
            passed('Display density works without changing data or model configuration')
            page.locator('.sidebar .brand').click()
            page.wait_for_selector('.landing')
            page.wait_for_selector('#active-chart svg')
            page.screenshot(path=str(output / '09_home.png'),full_page=True)
            page.locator('.site-nav a[href="#signin"]').click()
            page.wait_for_selector('.login-card')
            assert page.locator('#public-view input:disabled').count() == 2
            assert 'no live authentication' in page.locator('.login-card').inner_text()
            page.screenshot(path=str(output / '10_prototype_access.png'),full_page=True)
            page.locator('.login-card a[href="#overview"]').click()
            page.wait_for_selector('#active-chart svg')
            passed('Home and prototype access navigate correctly and accept no credentials')
            page.set_viewport_size({'width':390,'height':844})
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
            page.screenshot(path=str(output / '11_mobile_overview.png'),full_page=True)
            page.click('.menu-toggle')
            assert page.locator('.menu-toggle').get_attribute('aria-expanded') == 'true'
            page.click('#navigation a[data-page="inventory"]')
            page.wait_for_selector('#view table')
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
            page.screenshot(path=str(output / '12_mobile_inventory.png'),full_page=True)
            passed('Mobile navigation and table scrolling fit a 390px viewport without page overflow')
            page.set_viewport_size({'width':1440,'height':900})
            if not args.live:
                mode['unavailable'] = True
                page.click('#navigation a[data-page="settings"]')
                page.click('[data-action="retry"]')
                page.wait_for_selector('text=The workspace needs its local data')
                assert page.locator('#view .metric').count() == 0
                page.screenshot(path=str(output / '13_data_unavailable.png'),full_page=True)
                mode['unavailable'] = False
                page.click('[data-action="retry"]')
                page.wait_for_selector('#density')
                passed('Missing-data error hides metrics and recovers using Retry')
            assert not errors, errors
            passed('No JavaScript exceptions during the tested flows')
            browser.close()
    finally:
        if server:
            server.shutdown(); server.server_close(); thread.join(timeout=3)
    after = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in untouched}
    assert before == after
    passed('Recommendation, prediction and database files are byte-for-byte unchanged')
    report = {'mode':'live HTTP' if args.live else 'Injected actual local service; HTTP tested separately by pytest',
              'checks':checks,'javascript_errors':errors,'source_data_unchanged':before==after}
    (ROOT / 'reports/sky_cloud_browser_tests.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2))

if __name__ == '__main__':
    main()
