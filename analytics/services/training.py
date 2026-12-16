"""模型訓練：時間切分、TimeSeriesSplit 交叉驗證、Test 評估、產出 artifacts。"""
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from django.conf import settings
from sklearn.base import clone
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (HistGradientBoostingClassifier,
                              HistGradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline

from . import explain, features, metrics

SEED = 42
TASKS = ('clf', 'reg')
SCENARIOS = ('pre', 'post')
ALGO_LABELS = {
    'baseline': '基準 (Dummy)',
    'lr': 'Logistic / Poisson 迴歸',
    'rf': 'Random Forest',
    'hgb': 'Gradient Boosting (HGB)',
}
# 選最佳模型依據（以 CV 結果選，避免偷看 Test）
SELECT_BY = {'clf': ('auc', True), 'reg': ('poisson_dev', False)}


def get_candidates(task: str) -> dict:
    if task == 'clf':
        return {
            'baseline': DummyClassifier(strategy='prior'),
            # 用預設正則化強度（舊版 C=1.0 = 新版 alpha=1.0），不指定參數名稱以相容 scikit-learn 新舊版本
            'lr': LogisticRegression(max_iter=2000),
            'rf': RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
                                         random_state=SEED, n_jobs=-1),
            'hgb': HistGradientBoostingClassifier(learning_rate=0.05, max_iter=300,
                                                  max_leaf_nodes=15, l2_regularization=1.0,
                                                  random_state=SEED),
        }
    return {
        'baseline': DummyRegressor(strategy='mean'),
        'lr': PoissonRegressor(alpha=1e-3, max_iter=2000),
        'rf': RandomForestRegressor(n_estimators=300, min_samples_leaf=5,
                                    random_state=SEED, n_jobs=-1),
        'hgb': HistGradientBoostingRegressor(loss='poisson', learning_rate=0.05, max_iter=300,
                                             max_leaf_nodes=15, l2_regularization=1.0,
                                             random_state=SEED),
    }


def make_pipeline(estimator, scenario: str) -> Pipeline:
    return Pipeline([('prep', features.build_preprocessor(scenario)), ('model', estimator)])


def _predict(pipe, X, task):
    return pipe.predict_proba(X)[:, 1] if task == 'clf' else pipe.predict(X)


def _score(y, p, task):
    return metrics.clf_metrics(y, p) if task == 'clf' else metrics.reg_metrics(y, p)


def cross_validate_ts(pipe, X, y, task, n_splits=5) -> dict:
    scores = []
    for tr, va in TimeSeriesSplit(n_splits=n_splits).split(X):
        p = clone(pipe).fit(X.iloc[tr], y.iloc[tr])
        scores.append(_score(y.iloc[va], _predict(p, X.iloc[va], task), task))
    return {k: [float(np.mean([s[k] for s in scores])), float(np.std([s[k] for s in scores]))]
            for k in scores[0]}


def artifacts_dir() -> Path:
    d = Path(settings.ARTIFACTS_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_key(task, scenario, algo) -> str:
    return f'{task}_{scenario}_{algo}'


def train_all(df, cutoff=None, log=print) -> dict:
    """訓練 4 演算法 × 2 情境 × 2 任務，寫入 DB 與 artifacts/metrics.json。"""
    from analytics.models import ModelMetric, ModelRun

    cutoff = cutoff or settings.TEST_CUTOFF
    df = features.add_derived(df)
    train, test = features.time_split(df, cutoff)
    rng = lambda d: f"{d['publish_date'].min():%Y-%m-%d} ~ {d['publish_date'].max():%Y-%m-%d}"
    out = {
        'generated_at': datetime.now().isoformat(timespec='seconds'),
        'cutoff': cutoff, 'train_range': rng(train), 'test_range': rng(test),
        'n_train': len(train), 'n_test': len(test),
        'train_pos_rate': float(train[features.TARGET_CLF].mean()),
        'test_pos_rate': float(test[features.TARGET_CLF].mean()),
        'runs': {},
    }
    adir = artifacts_dir()
    ModelRun.objects.all().delete()

    for task in TASKS:
        for scenario in SCENARIOS:
            Xtr, ytr = features.get_xy(train, scenario, task)
            Xte, yte = features.get_xy(test, scenario, task)
            group = {}
            for algo, est in get_candidates(task).items():
                pipe = make_pipeline(est, scenario)
                cv = cross_validate_ts(pipe, Xtr, ytr, task)
                pipe.fit(Xtr, ytr)
                p = _predict(pipe, Xte, task)
                test_scores = {k: float(v) for k, v in _score(yte, p, task).items()}
                if task == 'clf':
                    curves = {'roc': metrics.roc_points(yte, p),
                              'confusion': metrics.confusion(yte, p),
                              'calibration': metrics.calibration_points(yte, p)
                              if algo != 'baseline' else []}
                else:
                    curves = {'scatter': metrics.scatter_points(yte, p),
                              'lift': metrics.lift_by_decile(yte, p)}
                imp = (explain.permutation_importance_top(pipe, Xte, yte, task)
                       if algo != 'baseline' else [])
                key = run_key(task, scenario, algo)
                path = adir / f'{key}.joblib'
                joblib.dump(pipe, path)
                run = ModelRun.objects.create(
                    task=task, scenario=scenario, algo=algo,
                    params={k: str(v) for k, v in est.get_params().items()},
                    train_range=out['train_range'], test_range=out['test_range'],
                    artifact_path=str(path))
                ModelMetric.objects.bulk_create(
                    [ModelMetric(run=run, split='cv', name=k, value=v[0], std=v[1])
                     for k, v in cv.items()] +
                    [ModelMetric(run=run, split='test', name=k, value=v)
                     for k, v in test_scores.items()])
                group[algo] = {'id': run.id, 'key': key, 'task': task, 'scenario': scenario,
                               'algo': algo, 'label': ALGO_LABELS[algo], 'cv': cv,
                               'test': test_scores, 'curves': curves, 'importance': imp,
                               'is_best': False}
                log(f'  {key:<16} test=' + ', '.join(f'{k}={v:.3f}' for k, v in test_scores.items()))
            metric, higher = SELECT_BY[task]
            cands = [a for a in group if a != 'baseline']
            best = (max if higher else min)(cands, key=lambda a: group[a]['cv'][metric][0])
            group[best]['is_best'] = True
            ModelRun.objects.filter(id=group[best]['id']).update(is_best=True)
            log(f'  => best {task}/{scenario}: {best}')
            if task == 'reg':
                out.setdefault('calibration', {})[scenario] = fit_calibrator(
                    make_pipeline(get_candidates('reg')[best], scenario), Xtr, ytr, Xte, yte,
                    joblib.load(adir / f'{run_key(task, scenario, best)}.joblib'), scenario)
                log(f"  => calibration {scenario}: {out['calibration'][scenario]}")
            for algo, r in group.items():
                out['runs'][r['key']] = r

    (adir / 'metrics.json').write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                       encoding='utf-8')
    load_metrics.cache_clear()
    load_model.cache_clear()
    load_calibrator.cache_clear()
    return out


CAP_GROUP_SIZE = 60  # 上限依據：訓練期預測最高的一組貼文至少要有這麼多筆


class PowerCalibrator:
    """次方校準：校準後 = min(a × 原始預測^b, cap)。

    - a、b 以 Poisson 迴歸在 log(原始預測) 上擬合；b < 1 代表高預測值往下收斂，
      修正「從大量組合挑出最佳者時高估」的問題。
    - 曲線平滑、單調遞增，沒有 Isotonic 的階梯，付費與未付費的倍數差異得以保留。
    - cap = 訓練期 out-of-fold 預測最高的 CAP_GROUP_SIZE 筆貼文的實際平均到店人數，
      即「單則預估不超過資料中表現最好的一群貼文實際做到的水準」。
    """

    def __init__(self, a: float, b: float, cap: float):
        self.a, self.b, self.cap = float(a), float(b), float(cap)

    def predict(self, x):
        x = np.clip(np.asarray(x, dtype=float), 1e-3, None)
        return np.minimum(self.a * x ** self.b, self.cap)

    @classmethod
    def fit(cls, raw, y, group_size=CAP_GROUP_SIZE):
        raw = np.clip(np.asarray(raw, dtype=float), 1e-3, None)
        y = np.asarray(y, dtype=float)
        lr = PoissonRegressor(alpha=0, max_iter=1000)
        lr.fit(np.log(raw).reshape(-1, 1), y)
        top = np.argsort(-raw)[:group_size]
        return cls(np.exp(lr.intercept_), lr.coef_[0], y[top].mean())


def fit_calibrator(pipe, Xtr, ytr, Xte, yte, fitted, scenario) -> dict:
    """以訓練期 out-of-fold 預測擬合次方校準（不使用 Test），修正高預測值的高估。"""
    oof_p, oof_y = [], []
    for tr, va in TimeSeriesSplit(n_splits=5).split(Xtr):
        p = clone(pipe).fit(Xtr.iloc[tr], ytr.iloc[tr])
        oof_p.append(p.predict(Xtr.iloc[va]))
        oof_y.append(ytr.iloc[va].to_numpy())
    cal_model = PowerCalibrator.fit(np.concatenate(oof_p), np.concatenate(oof_y))
    joblib.dump(cal_model, artifacts_dir() / f'calib_reg_{scenario}.joblib')
    raw = np.clip(fitted.predict(Xte), 0, None)
    cal = cal_model.predict(raw)
    yte = np.asarray(yte)
    top = np.argsort(-raw)[:max(1, len(raw) // 10)]
    return {
        'method': 'power', 'a': round(cal_model.a, 4), 'b': round(cal_model.b, 4),
        'test_mae_raw': float(metrics.mean_absolute_error(yte, raw)),
        'test_mae_cal': float(metrics.mean_absolute_error(yte, cal)),
        'top10_actual': float(yte[top].mean()),
        'top10_raw': float(raw[top].mean()),
        'top10_cal': float(cal[top].mean()),
        'max_cal': cal_model.cap,
    }


@lru_cache(maxsize=4)
def load_calibrator(scenario='pre'):
    p = artifacts_dir() / f'calib_reg_{scenario}.joblib'
    return joblib.load(p) if p.exists() else None


@lru_cache(maxsize=1)
def load_metrics() -> dict | None:
    p = artifacts_dir() / 'metrics.json'
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding='utf-8'))


def best_algo(task, scenario) -> str | None:
    m = load_metrics()
    if not m:
        return None
    for r in m['runs'].values():
        if r['task'] == task and r['scenario'] == scenario and r['is_best']:
            return r['algo']
    return None


@lru_cache(maxsize=32)
def load_model(task, scenario, algo='best'):
    if algo == 'best':
        algo = best_algo(task, scenario)
        if algo is None:
            return None
    p = artifacts_dir() / f'{run_key(task, scenario, algo)}.joblib'
    return joblib.load(p) if p.exists() else None


def models_ready() -> bool:
    return load_metrics() is not None
