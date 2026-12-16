import numpy as np
import pytest
from analytics.models import ModelRun
from analytics.services import data_loader, training


def _run(out, task, scenario, algo):
    return out['runs'][training.run_key(task, scenario, algo)]


def test_all_runs_created(trained):
    assert len(trained['runs']) == 16
    assert ModelRun.objects.count() == 16
    assert ModelRun.objects.filter(is_best=True).count() == 4


def test_best_beats_baseline_clf(trained):
    for sc in training.SCENARIOS:
        best = training.best_algo('clf', sc)
        assert best != 'baseline'
        assert _run(trained, 'clf', sc, best)['test']['auc'] > \
            _run(trained, 'clf', sc, 'baseline')['test']['auc'] + 0.05


def test_best_beats_baseline_reg(trained):
    for sc in training.SCENARIOS:
        best = training.best_algo('reg', sc)
        assert _run(trained, 'reg', sc, best)['test']['mae'] < \
            _run(trained, 'reg', sc, 'baseline')['test']['mae']


def test_post_better_than_pre(trained):
    pre = _run(trained, 'clf', 'pre', training.best_algo('clf', 'pre'))['test']['auc']
    post = _run(trained, 'clf', 'post', training.best_algo('clf', 'post'))['test']['auc']
    assert post > pre


def test_models_loadable(trained):
    for t in training.TASKS:
        for s in training.SCENARIOS:
            assert training.load_model(t, s) is not None


def test_calibrator_caps_predictions(trained):
    cal = training.load_calibrator('pre')
    assert cal is not None
    c = trained['calibration']['pre']
    assert c['max_cal'] < 22  # 不超過歷史最大值
    assert abs(c['top10_cal'] - c['top10_actual']) <= abs(c['top10_raw'] - c['top10_actual'])


def test_cv_reproducible(trained):
    from analytics.services import features
    df = features.add_derived(data_loader.get_dataframe())
    tr, _ = features.time_split(df, '2026-01-01')
    X, y = features.get_xy(tr, 'pre', 'clf')
    pipe = training.make_pipeline(training.get_candidates('clf')['lr'], 'pre')
    a = training.cross_validate_ts(pipe, X, y, 'clf')
    b = training.cross_validate_ts(pipe, X, y, 'clf')
    assert a == b


def test_power_calibrator_monotone_and_capped(trained):
    cal = training.load_calibrator('pre')
    c = trained['calibration']['pre']
    assert c['method'] == 'power'
    assert cal.b < 1                      # 高預估往下收斂
    xs = np.linspace(0.1, 1.5, 15)        # 上限以下的區段
    assert np.all(np.diff(cal.predict(xs)) > 0)
    assert cal.predict([1e6])[0] == pytest.approx(cal.cap)
    assert cal.cap < 22                   # 不超過歷史最大值


def test_calibration_reduces_top_overestimate(trained):
    c = trained['calibration']['pre']
    assert c['test_mae_cal'] <= c['test_mae_raw'] + 0.01
    assert c['top10_cal'] - c['top10_actual'] < c['top10_raw'] - c['top10_actual']
