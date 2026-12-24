"""Real local HTTP browser checks, using disposable accounts and supplied project outputs.

Requires Playwright and Chromium. No user account or retail data is overwritten.
"""
from __future__ import annotations
from pathlib import Path
import json
import os
import secrets
import shutil
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from run_dashboard import create_server


def main():
    output = ROOT / 'reports' / 'auth_screenshots'
    output.mkdir(parents=True, exist_ok=True)
    checks = []
    def passed(name):
        checks.append({'check': name, 'status': 'passed'})
    with tempfile.TemporaryDirectory(prefix='stockwise-browser-') as temp:
        auth_path = Path(temp) / 'users.db'
        server = create_server(0, ROOT, auth_path=auth_path)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        email = f'browser-{secrets.token_hex(4)}@example.test'
        password = 'Temporary browser passphrase ' + secrets.token_urlsafe(12)
        try:
            with sync_playwright() as playwright:
                executable = os.environ.get('STOCKWISE_CHROMIUM_PATH') or shutil.which('chromium')
                browser = playwright.chromium.launch(headless=True, **({'executable_path': executable} if executable else {}))
                context = browser.new_context(viewport={'width':1440,'height':1000})
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                # The optional Google font is not needed for functional tests.
                page.route('https://fonts.googleapis.com/**', lambda route: route.abort())
                page.goto(base + '/#inventory')
                expect(page.locator('#access-form')).to_be_visible()
                assert '/login' in page.url
                passed('Anonymous workspace request redirects to real sign-in form')
                for path in ['/api/meta','/api/inventory','/api/forecast?store=S001&product=P001','/api/performance','/api/export']:
                    assert context.request.get(base + path).status == 401
                passed('All data endpoints deny anonymous requests')
                page.screenshot(path=str(output/'01_login.png'),full_page=True)
                page.click('#switch-link')
                expect(page.locator('#name')).to_be_visible()
                page.fill('#name','Project Tester')
                page.fill('#email',email)
                page.fill('#password',password)
                page.fill('#confirm-password','A different test passphrase')
                page.click('#submit-access')
                expect(page.locator('#form-message')).to_contain_text('do not match')
                passed('Registration rejects mismatched confirmation')
                page.fill('#confirm-password',password)
                # Do not export a screenshot containing a user's credentials, even a test fixture.
                page.fill('#name','');page.fill('#email','');page.fill('#password','');page.fill('#confirm-password','')
                page.screenshot(path=str(output/'02_register.png'),full_page=True)
                page.fill('#name','Project Tester');page.fill('#email',email)
                page.fill('#password',password);page.fill('#confirm-password',password)
                page.click('#submit-access')
                page.wait_for_url('**/login?registered=1')
                expect(page.locator('#form-message')).to_contain_text('Account created')
                assert context.request.get(base+'/api/inventory').status == 401
                passed('Account creation persists but still requires explicit sign-in')
                page.fill('#email',email);page.fill('#password','An incorrect long password')
                page.click('#submit-access')
                expect(page.locator('#form-message')).to_contain_text('Incorrect email or password')
                passed('Incorrect credentials do not open the workspace')
                page.fill('#password',password);page.click('#submit-access')
                page.wait_for_url(base+'/')
                expect(page.locator('#view h1')).to_contain_text('Your inventory')
                expect(page.locator('#account-name')).to_have_text('Project Tester')
                passed('Successful sign-in opens the workspace and shows the registered name')
                cookies=context.cookies()
                cookie=next(c for c in cookies if c['name'].startswith('stockwise_session_'))
                assert cookie['httpOnly'] and cookie['sameSite']=='Strict'
                assert page.evaluate('localStorage.getItem("password")') is None
                passed('Session uses an HttpOnly SameSite cookie, not a browser-stored password')
                response=context.request.get(base+'/api/inventory')
                assert response.status==200 and len(response.json())==240
                original=response.json()
                passed('Authenticated inventory contains the 240 supplied product-store pairs')
                page.click('[data-page="inventory"]')
                expect(page.locator('.table-scroll tbody tr')).to_have_count(5)
                page.select_option('#store','S001');page.select_option('#product','P001')
                expect(page.locator('.table-scroll tbody tr')).to_have_count(1)
                passed('Original inventory search and pair filtering remain functional')
                page.click('[data-page="forecast"]')
                expect(page.locator('#active-chart svg')).to_be_visible()
                expect(page.locator('#forecast-table tbody tr')).to_have_count(7)
                passed('Forecast chart and daily rows use the saved project predictions')
                page.fill('#from','2026-09-01');page.fill('#to','2026-09-30');page.click('[data-action="dates"]')
                expect(page.locator('#active-chart svg')).to_be_visible()
                passed('Forecast date filtering remains functional')
                with page.expect_download() as download:
                    page.click('[data-action="export-forecast"]')
                assert download.value.suggested_filename.endswith('.csv')
                passed('Authenticated CSV export works')
                page.click('[data-page="purchase"]')
                expect(page.locator('#view h1')).to_have_text('Purchase plan')
                page.click('[data-action="clear"]')
                page.select_option('#status','blocked')
                expect(page.locator('.pagination')).to_contain_text('22')
                page.locator('[data-detail]').first.click()
                expect(page.locator('#details-title')).to_have_text('Recommendation blocked')
                page.click('#close-dialog')
                passed('All 22 inconsistent pairs remain blocked in the purchase plan')
                page.click('[data-page="performance"]')
                expect(page.locator('.model-bars .model-bar')).to_have_count(4)
                page.select_option('#fold','1')
                expect(page.locator('.model-bars .model-bar')).to_have_count(4)
                passed('Saved model comparisons are shown for the selected validation fold')
                page.click('[data-page="branches"]')
                expect(page.locator('.table-scroll tbody tr')).to_have_count(5)
                page.click('[data-page="settings"]')
                expect(page.locator('#view')).to_contain_text('Registered access')
                expect(page.locator('#view')).to_contain_text('Email ownership is not verified')
                passed('Branches and truthful account settings remain available')
                page.click('#logout')
                page.wait_for_url('**/login')
                assert context.request.get(base+'/api/export').status==401
                page.goto(base+'/')
                assert page.url.endswith('/login')
                passed('Sign-out invalidates the server session and blocks direct re-entry')
                page.set_viewport_size({'width':390,'height':844})
                page.goto(base+'/register')
                expect(page.locator('#access-form')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.screenshot(path=str(output/'03_mobile_register.png'),full_page=True)
                passed('Registration fits a narrow mobile viewport')
                # Logging in a second time verifies persistent accounts without re-registration.
                page.goto(base+'/login');page.fill('#email',email);page.fill('#password',password)
                page.click('#submit-access');page.wait_for_url(base+'/')
                expect(page.locator('#view h1')).to_contain_text('Your inventory')
                assert context.request.get(base+'/api/inventory').json()==original
                passed('Returning users sign in without re-registering; source data are identical')
                assert not errors, errors
                passed('No uncaught JavaScript exceptions in the tested registration and workspace flow')
                context.close();browser.close()
        finally:
            server.shutdown();server.server_close();worker.join(timeout=5)
    result={'mode':'Actual loopback HTTP server, temporary account DB, supplied project data', 'checks':checks}
    (output.parent/'auth_browser_tests.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(f'{len(checks)} browser checks passed.')

if __name__=='__main__':
    main()
