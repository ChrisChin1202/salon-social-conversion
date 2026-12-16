import pytest

from analytics.services import simulator
from analytics.services.simulator import SimulationError


def _params(**kw):
    p = {'salon_id': 'S01', 'n_posts': 6, 'budget': 4500, 'paid_cost': 1500,
         'discount_pct': 0, 'month': 6, 'platforms': ['Instagram', 'TikTok'],
         'weekdays': ['週六'], 'hours': [12, 19]}
    p.update(kw)
    return p


def test_paid_not_worse_on_average(trained):
    p = simulator.parse_params(_params())
    prof = simulator._salon_profile('S01')
    pred = simulator.predict_scenarios(simulator.make_scenarios(p, prof))
    assert pred['v1'].mean() >= pred['v0'].mean()


def test_zero_budget_no_paid(trained):
    r = simulator.evaluate_budget(_params(budget=0))
    assert r['summary']['paid_posts'] == 0
    assert r['summary']['spend'] == 0
    assert r['summary']['roi'] is None


def test_budget_not_exceeded(trained):
    r = simulator.evaluate_budget(_params(budget=4000, paid_cost=1500))
    assert r['summary']['spend'] <= 4000
    assert r['summary']['paid_posts'] <= 2


def test_summary_math(trained):
    r = simulator.evaluate_budget(_params(discount_pct=10))
    s = r['summary']
    assert len(r['recommendations']) == 6
    assert s['net'] == pytest.approx(s['gross_revenue'] - s['discount_cost'] - s['spend'], abs=2)
    assert s['discount_cost'] == pytest.approx(s['gross_revenue'] * 0.10, abs=2)
    if s['spend']:
        assert s['roi'] == pytest.approx(s['net'] / s['spend'], abs=1e-2)
    assert len(r['budget_curve']) == 7


def test_invalid_params(trained):
    with pytest.raises(SimulationError):
        simulator.evaluate_budget(_params(n_posts=0))
    with pytest.raises(SimulationError):
        simulator.evaluate_budget(_params(salon_id='XX'))


def test_predict_single(trained):
    r = simulator.predict_single({'salon_id': 'S02', 'weekday': '週五', 'platform': 'TikTok',
                                  'content_type': 'Reels短影音', 'topic': '改造前後',
                                  'cta_type': '點擊預約連結', 'posting_hour': 20,
                                  'paid_promotion': 1, 'discount_pct': 0, 'month': 3})
    assert 0 <= r['prob'] <= 1
    assert r['visits'] >= 0
    assert r['input']['video_length_sec'] > 0


def test_predict_single_missing(trained):
    with pytest.raises(SimulationError):
        simulator.predict_single({'salon_id': 'S02'})


BASE_SINGLE = {'salon_id': 'S02', 'weekday': '週五', 'platform': 'TikTok',
               'content_type': 'Reels短影音', 'topic': '改造前後',
               'cta_type': '點擊預約連結', 'posting_hour': 20,
               'paid_promotion': 1, 'discount_pct': 0, 'month': 3}


@pytest.mark.parametrize('field,value', [
    ('platform', 'Threads'), ('content_type', '直播'), ('topic', '不存在'),
    ('cta_type', '亂填'), ('weekday', 'Monday'), ('posting_hour', 3),
    ('posting_hour', 23), ('paid_promotion', 2), ('discount_pct', 80), ('month', 13),
])
def test_predict_single_rejects_out_of_range(trained, field, value):
    with pytest.raises(SimulationError):
        simulator.predict_single({**BASE_SINGLE, field: value})


def test_simulate_rejects_out_of_range(trained):
    with pytest.raises(SimulationError):
        simulator.evaluate_budget(_params(platforms=['Threads']))
    with pytest.raises(SimulationError):
        simulator.evaluate_budget(_params(hours=[6]))
    with pytest.raises(SimulationError):
        simulator.evaluate_budget(_params(weekdays=['Monday']))


def test_paid_gain_varies(trained):
    """修正前，校準上限讓推薦貼文的付費增量幾乎都是同一個值；修正後應隨貼文不同而變化。"""
    r = simulator.evaluate_budget({'salon_id': 'S01', 'n_posts': 8, 'budget': 6000})
    assert len({x['gain_visits'] for x in r['recommendations']}) >= 4


def test_recommendation_within_cap(trained):
    """單則預估不超過校準上限（訓練期表現最好一群貼文的實際平均）。"""
    r = simulator.evaluate_budget({'salon_id': 'S01', 'n_posts': 8, 'budget': 6000})
    cap = trained['calibration']['pre']['max_cal']
    assert max(x['visits'] for x in r['recommendations']) <= cap + 1e-6
