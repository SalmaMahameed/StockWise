"""Sky & Cloud presentation and authorized local HTTP safeguards."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from run_dashboard import create_server
from stockwise.webdata import DashboardData


@contextmanager
def running(root):
    with tempfile.TemporaryDirectory() as temp:
        server = create_server(0, root, auth_path=Path(temp) / 'users.db')
        server.auth_store.register('HTTP Test', 'http@example.test', 'Temporary test passphrase 47!', 'Temporary test passphrase 47!')
        token, _ = server.auth_store.login('http@example.test', 'Temporary test passphrase 47!')
        opener = urllib.request.build_opener()
        opener.addheaders = [('Cookie', f'stockwise_session_{server.server_port}={token}')]
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        def get(path):
            try:
                with opener.open(f'http://127.0.0.1:{server.server_port}' + path) as response:
                    return response.status, response.read(), response.headers
            except urllib.error.HTTPError as error:
                return error.code, error.read(), error.headers
        try:
            yield get
        finally:
            server.shutdown(); server.server_close(); worker.join(timeout=3)


@pytest.fixture(scope='module')
def data():
    return DashboardData(ROOT)


def test_display_join_preserves_recommendations(data):
    original = pd.read_csv(ROOT / 'outputs/recommendations.csv', encoding='utf-8-sig').fillna('')
    displayed = pd.DataFrame(data.inventory())
    pd.testing.assert_frame_equal(original, displayed[original.columns], check_dtype=False)


def test_seven_day_summary_is_derived_from_saved_predictions(data):
    prediction = pd.read_csv(ROOT / 'outputs/holdout_predictions.csv')
    days = sorted(prediction.date.unique())[:7]
    expected = prediction[prediction.date.isin(days)].groupby(['store_id','product_id']).predicted_units_sold.sum()
    actual = pd.DataFrame(data.inventory()).set_index(['store_id','product_id']).forecast_7d
    pd.testing.assert_series_equal(expected.sort_index(), actual.sort_index(), check_names=False)


def test_category_names_remain_the_original_source_values(data):
    products = pd.read_csv(ROOT / 'data/raw/products.csv', encoding='utf-8-sig').set_index('product_id')
    assert all(row['category_he'] == products.loc[row['product_id'], 'category_he'] for row in data.inventory())


def test_metadata_distinguishes_snapshot_and_authentication(data):
    meta = data.meta()
    assert meta['as_of'] == '2026-08-31'
    assert meta['forecast_start'] == '2026-09-01'
    assert meta['forecast_end'] == '2026-10-31'
    assert meta['synthetic_data'] is True
    # Authentication is enforced by the HTTP layer, not by direct Python data access.
    with running(ROOT) as get:
        assert json.loads(get('/api/meta')[1])['authentication'] is True


def test_performance_keeps_model_selection_and_simulation_scope(data):
    result = data.performance()
    assert result['selection']['third_fold_used_for_selection'] is False
    assert result['simulation_assumptions']['included_series'] == 217
    assert len(result['metrics']) == 12


@pytest.mark.parametrize('path,mime', [('/', 'text/html'),('/styles.css','text/css'),('/app.js','text/javascript'),('/assets/cloud.svg','image/svg+xml'),('/assets/menu-marker.svg','image/svg+xml')])
def test_static_assets_are_served_with_explicit_types(path, mime):
    with running(ROOT) as get:
        code, body, headers = get(path)
        assert code == 200 and body
        assert headers['Content-Type'].startswith(mime)
        assert headers['X-Content-Type-Options'] == 'nosniff'


@pytest.mark.parametrize('path', ['/database/stockwise.db','/data/raw/products.csv','/.env','/assets/../../database/stockwise.db','/assets/%2e%2e/%2e%2e/database/stockwise.db','/run_pipeline.py','/database/users.db'])
def test_arbitrary_local_files_cannot_be_downloaded(path):
    with running(ROOT) as get:
        assert get(path)[0] == 404


def test_missing_package_renders_shell_and_recovers_after_setup(tmp_path):
    shutil.copytree(ROOT / 'web', tmp_path / 'web')
    with running(tmp_path) as get:
        assert get('/')[0] == 200
        code, body, _ = get('/api/meta')
        assert code == 503 and json.loads(body)['code'] == 'data_unavailable'
        assert str(tmp_path).encode() not in body
        for folder, names in {'outputs':['recommendations.csv','holdout_predictions.csv'],
                              'reports':['validation_metrics.csv','data_quality.csv','simulation_results.csv','eda_insights.json','model_selection.json']}.items():
            (tmp_path / folder).mkdir()
            for name in names:
                shutil.copyfile(ROOT / folder / name, tmp_path / folder / name)
        assert get('/api/meta')[0] == 200


def test_missing_database_does_not_create_an_empty_file(tmp_path):
    shutil.copytree(ROOT / 'web', tmp_path / 'web')
    for folder in ['outputs','reports']:
        (tmp_path / folder).mkdir()
    for relative in ['outputs/recommendations.csv','outputs/holdout_predictions.csv','reports/validation_metrics.csv','reports/data_quality.csv','reports/simulation_results.csv','reports/eda_insights.json','reports/model_selection.json']:
        shutil.copyfile(ROOT / relative, tmp_path / relative)
    with running(tmp_path) as get:
        assert get('/api/forecast?store=S001&product=P001')[0] == 500
    assert not (tmp_path / 'database/stockwise.db').exists()


def test_get_requests_leave_core_artifacts_unchanged():
    files = [ROOT / name for name in ['outputs/recommendations.csv','outputs/holdout_predictions.csv','database/stockwise.db']]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in files]
    with running(ROOT) as get:
        for url in ['/api/meta','/api/inventory','/api/performance','/api/forecast?store=S001&product=P001']:
            assert get(url)[0] == 200
    assert before == [hashlib.sha256(path.read_bytes()).hexdigest() for path in files]


def test_asset_root_dimensions_are_preserved():
    for name, dimension in [('cloud.svg','32'),('menu-marker.svg','8')]:
        node = ET.parse(ROOT / 'web/assets' / name).getroot()
        assert node.attrib['width'] == node.attrib['height'] == dimension


def test_no_temporary_figma_asset_urls_are_used_at_runtime():
    for filename in ['web/index.html','web/styles.css','web/app.js','web/auth.html']:
        assert 'figma.com/api/mcp/asset' not in (ROOT / filename).read_text()
