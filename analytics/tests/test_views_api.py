import json

import pytest

PAGES = ['/', '/methodology/', '/models/', '/simulator/', '/predict/']


@pytest.mark.parametrize('url', PAGES)
def test_pages_ok(client, trained, url):
    r = client.get(url)
    assert r.status_code == 200
    html = r.content.decode()
    assert '尚未訓練模型' not in html
    assert 'id="export-html"' in html  # 右上方輸出 HTML 按鈕


def test_kpis_filter(client, trained):
    all_ = client.get('/api/kpis/').json()
    tk = client.get('/api/kpis/', {'platform': 'TikTok'}).json()
    assert all_['posts'] == 2400
    assert 0 < tk['posts'] < 2400


@pytest.mark.parametrize('url', ['/api/trend/', '/api/funnel/', '/api/heatmap/',
                                 '/api/breakdown/platform/', '/api/breakdown/topic/'])
def test_get_apis(client, trained, url):
    r = client.get(url, {'salon': '沐光沙龍'})
    assert r.status_code == 200
    assert r.json()


def test_funnel_structure(client, trained):
    f = client.get('/api/funnel/').json()
    main = [d['name'] for d in f['main']]
    assert main == ['觸及', '觀看', '互動', '檔案瀏覽', '預約點擊', '到店']
    assert [d['name'] for d in f['branch']] == ['預約點擊', '預約詢問', '預約']
    # 主線到店直接接在預約點擊後 → 比例 = 點擊→到店轉化率，不會超過 100%
    assert 0 < f['main'][-1]['ratio'] < 1
    assert f['main'][0]['ratio'] is None and f['branch'][0]['value'] == f['main'][4]['value']
    k = client.get('/api/kpis/').json()
    assert abs(f['main'][-1]['ratio'] - k['conversion']) < 1e-3


def test_breakdown_unknown_dim(client, trained):
    assert client.get('/api/breakdown/foo/').status_code == 404


def test_model_metrics_and_curves(client, trained):
    for task in ('clf', 'reg'):
        d = client.get('/api/models/metrics/', {'task': task, 'scenario': 'pre'}).json()
        assert len(d['rows']) == 4 and sum(r['is_best'] for r in d['rows']) == 1
        c = client.get(f"/api/models/curves/{d['rows'][1]['id']}/").json()
        assert ('roc' in c['curves']) if task == 'clf' else ('lift' in c['curves'])
    assert client.get('/api/models/metrics/', {'task': 'x'}).status_code == 400
    assert client.get('/api/models/curves/999999/').status_code == 404


def _post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type='application/json')


def test_simulate_api(client, trained):
    r = _post(client, '/api/simulate/', {'salon_id': 'S03', 'n_posts': 5, 'budget': 3000,
                                         'weekdays': ['週日'], 'hours': [18]})
    assert r.status_code == 200
    assert len(r.json()['recommendations']) == 5


def test_simulate_bad(client, trained):
    assert _post(client, '/api/simulate/', {'n_posts': 999}).status_code == 400
    r = client.post('/api/simulate/', data='not json', content_type='application/json')
    assert r.status_code == 400


def test_predict_api(client, trained):
    r = _post(client, '/api/predict/', {'salon_id': 'S01', 'weekday': '週一', 'platform': 'Facebook',
                                        'content_type': '單張照片', 'topic': '作品展示',
                                        'cta_type': '無明確CTA', 'posting_hour': 10,
                                        'paid_promotion': 0, 'discount_pct': 0, 'month': 1})
    assert r.status_code == 200 and 'prob' in r.json()
    assert _post(client, '/api/predict/', {'salon_id': 'S01'}).status_code == 400


def test_get_on_post_api(client, trained):
    assert client.get('/api/simulate/').status_code == 405
