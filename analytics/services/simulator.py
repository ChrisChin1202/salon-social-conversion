"""決策模擬：情境組合預測、預算分配、單筆預測。

假設（methodology 頁揭露）：
- 資料無廣告花費，付費推廣成本為參數 paid_cost（每則）。
- 折扣成本 = 預估營收 × discount_pct%。
- 客群以「髮廊 + 平台」代理。
"""
import itertools

import numpy as np
import pandas as pd
from django.conf import settings

from . import features, training
from .aggregates import WEEKDAYS
from .data_loader import get_dataframe

MAX_COMBOS = 30000
VIDEO_TYPES = {'Reels短影音', '限時動態'}


class SimulationError(ValueError):
    pass


CHOICE_FIELDS = {'platform': '平台', 'content_type': '內容形式', 'topic': '主題',
                 'cta_type': 'CTA'}


def _allowed() -> dict:
    """可接受的輸入值：類別取自訓練資料，時段取資料中出現過的範圍（避免外推）。"""
    df = get_dataframe()
    out = {k: set(df[k].unique()) for k in CHOICE_FIELDS}
    out['hour_min'], out['hour_max'] = int(df['posting_hour'].min()), int(df['posting_hour'].max())
    return out


def _check_choices(field: str, values, allowed: dict):
    bad = [v for v in values if v not in allowed[field]]
    if bad:
        raise SimulationError(f'{CHOICE_FIELDS[field]}不在資料範圍內: {", ".join(map(str, bad))}')


def _check_hours(hours, allowed: dict):
    lo, hi = allowed['hour_min'], allowed['hour_max']
    bad = [h for h in hours if not lo <= h <= hi]
    if bad:
        raise SimulationError(f'發布時段需介於 {lo}~{hi} 點（資料範圍），收到: {bad}')


def _salon_profile(salon_id: str) -> dict:
    df = get_dataframe()
    s = df[df['salon_id'] == salon_id]
    if s.empty:
        raise SimulationError(f'找不到髮廊 {salon_id}')
    vids = s[s['video_length_sec'] > 0].groupby('content_type')['video_length_sec'].median()
    return {
        'salon_id': salon_id,
        'salon_name': s['salon_name'].iloc[0],
        'avg_revenue': float(s['avg_revenue_per_visit_ntd'].mean()),
        'hist_avg_visits': float(s['attributed_store_visits'].mean()),
        'video_len': {k: int(v) for k, v in vids.items()},
    }


def _default_video_len(content_type, profile):
    if content_type not in VIDEO_TYPES:
        return 0
    return profile['video_len'].get(content_type, 20)


def build_rows(base: dict) -> pd.DataFrame:
    """由發布前特徵 dict 組成模型輸入（補齊衍生欄位）。"""
    df = pd.DataFrame(base if isinstance(base, list) else [base])
    df['is_weekend'] = df['weekday'].isin(['週六', '週日']).astype(int)
    df['is_video'] = (df['video_length_sec'] > 0).astype(int)
    df['has_discount'] = (df['discount_pct'] > 0).astype(int)
    cat, num = features.feature_columns('pre')
    return df[cat + num]


def _models():
    reg = training.load_model('reg', 'pre')
    clf = training.load_model('clf', 'pre')
    if reg is None or clf is None:
        raise SimulationError('尚未訓練模型，請先執行 python manage.py train_models')
    return reg, clf


def make_scenarios(p: dict, profile: dict) -> pd.DataFrame:
    opts = {
        'platform': p['platforms'], 'content_type': p['content_types'],
        'topic': p['topics'], 'cta_type': p['cta_types'],
        'weekday': p['weekdays'], 'posting_hour': p['hours'],
    }
    for k, v in opts.items():
        if not v:
            raise SimulationError(f'{k} 至少選一項')
    combos = list(itertools.product(*opts.values()))
    sampled = False
    if len(combos) > MAX_COMBOS:
        rng = np.random.default_rng(42)
        combos = [combos[i] for i in rng.choice(len(combos), MAX_COMBOS, replace=False)]
        sampled = True
    df = pd.DataFrame(combos, columns=list(opts))
    df['salon_id'] = profile['salon_id']
    df['video_length_sec'] = [_default_video_len(c, profile) for c in df['content_type']]
    df['discount_pct'] = int(p['discount_pct'])
    df['month'] = int(p['month'])
    df.attrs['sampled'] = sampled
    return df


def predict_visits(reg, X) -> np.ndarray:
    """迴歸預測 + 次方校準（高預測值往下收斂，並以資料中最佳貼文群的實際水準為上限）。"""
    raw = np.clip(reg.predict(X), 0, None)
    cal = training.load_calibrator('pre')
    return cal.predict(raw) if cal is not None else raw


def predict_scenarios(df: pd.DataFrame) -> pd.DataFrame:
    reg, clf = _models()
    out = df.copy()
    for paid in (0, 1):
        X = build_rows(out.assign(paid_promotion=paid).to_dict('records'))
        out[f'v{paid}'] = predict_visits(reg, X)
        out[f'p{paid}'] = clf.predict_proba(X)[:, 1]
    return out


def parse_params(data: dict) -> dict:
    o = get_dataframe()
    if o.empty:
        raise SimulationError('尚未匯入資料')

    def lst(key, default):
        v = data.get(key)
        return list(v) if v else list(default)

    try:
        p = {
            'salon_id': data.get('salon_id') or sorted(o['salon_id'].unique())[0],
            'platforms': lst('platforms', sorted(o['platform'].unique())),
            'content_types': lst('content_types', sorted(o['content_type'].unique())),
            'topics': lst('topics', sorted(o['topic'].unique())),
            'cta_types': lst('cta_types', sorted(o['cta_type'].unique())),
            'weekdays': lst('weekdays', WEEKDAYS),
            'hours': [int(h) for h in lst('hours', range(9, 22))],
            'discount_pct': int(data.get('discount_pct', 0)),
            'month': int(data.get('month', 1)),
            'n_posts': int(data.get('n_posts', 8)),
            'budget': float(data.get('budget', 6000)),
            'paid_cost': float(data.get('paid_cost', settings.DEFAULT_PAID_COST)),
        }
    except (TypeError, ValueError) as e:
        raise SimulationError(f'參數格式錯誤: {e}')
    if not 1 <= p['n_posts'] <= 60:
        raise SimulationError('貼文數需介於 1~60')
    if p['budget'] < 0 or p['paid_cost'] <= 0:
        raise SimulationError('預算需 ≥ 0、每則成本需 > 0')
    if not 0 <= p['discount_pct'] <= 50:
        raise SimulationError('折扣需介於 0~50%')
    if not 1 <= p['month'] <= 12:
        raise SimulationError('月份需介於 1~12')
    allowed = _allowed()
    for field, key in (('platform', 'platforms'), ('content_type', 'content_types'),
                       ('topic', 'topics'), ('cta_type', 'cta_types')):
        _check_choices(field, p[key], allowed)
    bad_wd = [w for w in p['weekdays'] if w not in WEEKDAYS]
    if bad_wd:
        raise SimulationError(f'星期格式錯誤: {", ".join(map(str, bad_wd))}')
    _check_hours(p['hours'], allowed)
    return p


def _allocate(chosen: pd.DataFrame, budget: float, cost: float, rev: float, disc: float):
    """貪婪法：依付費淨增益排序，在預算內且增益 > 0 才付費。"""
    chosen = chosen.copy()
    chosen['gain_visits'] = chosen['v1'] - chosen['v0']
    chosen['gain_net'] = chosen['gain_visits'] * rev * (1 - disc) - cost
    order = chosen.sort_values('gain_net', ascending=False).index.tolist()
    max_paid = int(budget // cost)
    chosen['paid'] = 0
    for idx in order[:max_paid]:
        if chosen.at[idx, 'gain_net'] > 0:
            chosen.at[idx, 'paid'] = 1
    # 預算曲線：付費 k 則（依增益順序）時的總到店與淨收益
    curve = []
    base_v = chosen['v0'].sum()
    cum_gain = 0.0
    for k in range(0, len(order) + 1):
        if k:
            cum_gain += chosen.at[order[k - 1], 'gain_visits']
        visits = base_v + cum_gain
        spend = k * cost
        net = visits * rev * (1 - disc) - spend
        curve.append({'paid_posts': k, 'spend': spend, 'visits': round(float(visits), 3),
                      'net': round(float(net), 0)})
    return chosen, curve


def evaluate_budget(data: dict) -> dict:
    p = parse_params(data)
    prof = _salon_profile(p['salon_id'])
    scen = make_scenarios(p, prof)
    pred = predict_scenarios(scen)
    rev, disc, cost = prof['avg_revenue'], p['discount_pct'] / 100, p['paid_cost']

    # 每個 (平台, 形式, 主題, CTA) 取最佳時段，避免推薦只差時段的重複組合
    group_cols = ['platform', 'content_type', 'topic', 'cta_type']
    best_idx = pred.groupby(group_cols)['v0'].idxmax()
    best = pred.loc[best_idx].sort_values('v0', ascending=False)
    chosen = best.head(p['n_posts'])
    if len(chosen) < p['n_posts']:  # 組合不足時重複使用最佳組合
        reps = int(np.ceil(p['n_posts'] / len(chosen)))
        chosen = pd.concat([chosen] * reps).head(p['n_posts'])
    chosen = chosen.reset_index(drop=True)
    chosen, curve = _allocate(chosen, p['budget'], cost, rev, disc)

    chosen['visits'] = np.where(chosen['paid'] == 1, chosen['v1'], chosen['v0'])
    chosen['prob'] = np.where(chosen['paid'] == 1, chosen['p1'], chosen['p0'])
    total_visits = float(chosen['visits'].sum())
    spend = float(chosen['paid'].sum() * cost)
    gross = total_visits * rev
    discount_cost = gross * disc
    net = gross - discount_cost - spend
    unpaid_visits = float(chosen['v0'].sum())
    hist_visits = prof['hist_avg_visits'] * p['n_posts']

    recs = [{
        'rank': i + 1, 'platform': r.platform, 'content_type': r.content_type,
        'topic': r.topic, 'cta_type': r.cta_type, 'weekday': r.weekday,
        'posting_hour': int(r.posting_hour), 'video_length_sec': int(r.video_length_sec),
        'paid': int(r.paid), 'prob': round(float(r.prob), 3),
        'visits': round(float(r.visits), 3), 'gain_visits': round(float(r.gain_visits), 3),
        'revenue': round(float(r.visits * rev * (1 - disc)), 0),
    } for i, r in enumerate(chosen.itertuples())]

    by_platform = (pred.groupby('platform')[['v0', 'v1']].mean().round(3)
                   .reset_index().to_dict('records'))
    by_topic = (pred.groupby('topic')[['v0', 'v1']].mean().round(3)
                .sort_values('v0', ascending=False).reset_index().to_dict('records'))

    return {
        'params': p, 'salon': {k: prof[k] for k in ('salon_id', 'salon_name', 'avg_revenue',
                                                   'hist_avg_visits')},
        'n_combos': int(len(pred)), 'sampled': bool(scen.attrs.get('sampled')),
        'models': {'reg': training.best_algo('reg', 'pre'), 'clf': training.best_algo('clf', 'pre')},
        'summary': {
            'visits': round(total_visits, 2), 'gross_revenue': round(gross, 0),
            'discount_cost': round(discount_cost, 0), 'spend': spend,
            'net': round(net, 0), 'roi': round(net / spend, 3) if spend else None,
            'paid_posts': int(chosen['paid'].sum()),
            'unpaid_visits': round(unpaid_visits, 2),
            'hist_visits': round(hist_visits, 2),
            'lift_vs_hist': round(total_visits / hist_visits - 1, 3) if hist_visits else None,
        },
        'recommendations': recs, 'budget_curve': curve,
        'by_platform': by_platform, 'by_topic': by_topic,
    }


optimize_budget = evaluate_budget


REQUIRED_SINGLE = ['salon_id', 'weekday', 'platform', 'content_type', 'topic', 'cta_type',
                   'posting_hour', 'paid_promotion', 'discount_pct', 'month']


def predict_single(data: dict) -> dict:
    missing = [k for k in REQUIRED_SINGLE if data.get(k) in (None, '')]
    if missing:
        raise SimulationError(f'缺少欄位: {", ".join(missing)}')
    prof = _salon_profile(data['salon_id'])
    try:
        row = {
            'salon_id': data['salon_id'], 'weekday': data['weekday'],
            'platform': data['platform'], 'content_type': data['content_type'],
            'topic': data['topic'], 'cta_type': data['cta_type'],
            'posting_hour': int(data['posting_hour']),
            'paid_promotion': int(data['paid_promotion']),
            'discount_pct': int(data['discount_pct']), 'month': int(data['month']),
        }
        vl = data.get('video_length_sec')
        row['video_length_sec'] = (int(vl) if vl not in (None, '')
                                   else _default_video_len(row['content_type'], prof))
    except (TypeError, ValueError) as e:
        raise SimulationError(f'參數格式錯誤: {e}')
    if row['weekday'] not in WEEKDAYS:
        raise SimulationError('weekday 錯誤')
    allowed = _allowed()
    for field in CHOICE_FIELDS:
        _check_choices(field, [row[field]], allowed)
    _check_hours([row['posting_hour']], allowed)
    if row['paid_promotion'] not in (0, 1):
        raise SimulationError('付費推廣只能是 0 或 1')
    if not 0 <= row['discount_pct'] <= 50:
        raise SimulationError('折扣需介於 0~50%')
    if not 1 <= row['month'] <= 12:
        raise SimulationError('月份需介於 1~12')
    if row['content_type'] not in VIDEO_TYPES:
        row['video_length_sec'] = 0
    reg, clf = _models()
    X = build_rows(row)
    visits = float(predict_visits(reg, X)[0])
    prob = float(clf.predict_proba(X)[0, 1])
    rev = prof['avg_revenue'] * (1 - row['discount_pct'] / 100)
    m = training.load_metrics()
    ra, ca = training.best_algo('reg', 'pre'), training.best_algo('clf', 'pre')
    return {
        'input': row, 'salon_name': prof['salon_name'],
        'prob': round(prob, 4), 'visits': round(visits, 3),
        'revenue': round(visits * rev, 0),
        'hist_avg_visits': round(prof['hist_avg_visits'], 3),
        'models': {
            'clf': {'algo': ca, 'label': training.ALGO_LABELS[ca],
                    'test': m['runs'][training.run_key('clf', 'pre', ca)]['test']},
            'reg': {'algo': ra, 'label': training.ALGO_LABELS[ra],
                    'test': m['runs'][training.run_key('reg', 'pre', ra)]['test']},
        },
    }
