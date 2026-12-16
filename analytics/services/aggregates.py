"""Dashboard 匯總資料。"""
import pandas as pd

WEEKDAYS = ['週一', '週二', '週三', '週四', '週五', '週六', '週日']
DIMENSIONS = {
    'platform': '平台', 'content_type': '內容形式', 'topic': '主題', 'cta_type': 'CTA',
    'salon_name': '髮廊', 'posting_hour': '發布時段', 'paid_promotion': '付費推廣',
    'discount_pct': '折扣%',
}
# 主線：到店轉化率定義為 到店 ÷ 預約點擊，所以到店直接接在預約點擊之後
FUNNEL_MAIN = [('reach', '觸及'), ('video_views', '觀看'), ('engagement', '互動'),
               ('profile_visits', '檔案瀏覽'), ('booking_link_clicks', '預約點擊'),
               ('attributed_store_visits', '到店')]
# 旁支：預約點擊之後的詢問與預約（到店含未預約直接來店，不在此路徑上）
FUNNEL_BRANCH = [('booking_link_clicks', '預約點擊'), ('booking_inquiries', '預約詢問'),
                 ('bookings', '預約')]


def kpis(df: pd.DataFrame) -> dict:
    clicks = int(df['booking_link_clicks'].sum())
    visits = int(df['attributed_store_visits'].sum())
    return {
        'posts': int(len(df)),
        'reach': int(df['reach'].sum()),
        'clicks': clicks,
        'visits': visits,
        'conversion': round(visits / clicks, 4) if clicks else 0.0,
        'revenue': int(df['estimated_attributed_revenue_ntd'].sum()),
        'visit_post_rate': round(float((df['attributed_store_visits'] > 0).mean()), 4) if len(df) else 0.0,
    }


def trend(df: pd.DataFrame, freq='M') -> dict:
    if df.empty:
        return {'periods': [], 'visits': [], 'revenue': [], 'posts': []}
    g = df.set_index('publish_date').resample('ME' if freq == 'M' else freq).agg(
        visits=('attributed_store_visits', 'sum'),
        revenue=('estimated_attributed_revenue_ntd', 'sum'),
        posts=('record_id', 'count'))
    return {'periods': [d.strftime('%Y-%m') for d in g.index],
            'visits': g['visits'].astype(int).tolist(),
            'revenue': g['revenue'].astype(int).tolist(),
            'posts': g['posts'].astype(int).tolist()}


def _stages(df: pd.DataFrame, spec) -> list[dict]:
    out, prev = [], None
    for col, label in spec:
        v = int(df[col].sum())
        out.append({'name': label, 'value': v,
                    'ratio': None if prev is None else (round(v / prev, 4) if prev else 0.0)})
        prev = v
    return out


def funnel(df: pd.DataFrame) -> dict:
    """main：主線漏斗；branch：預約點擊後的旁支。ratio = 本階段 ÷ 前一階段。"""
    main = _stages(df, FUNNEL_MAIN)
    reach = main[0]['value']
    return {
        'main': main,
        'branch': _stages(df, FUNNEL_BRANCH),
        'overall_per_10k_reach': round(main[-1]['value'] / reach * 1e4, 2) if reach else 0.0,
    }


def by_dimension(df: pd.DataFrame, dim: str) -> dict:
    if dim not in DIMENSIONS:
        raise ValueError(dim)
    g = df.groupby(dim).agg(
        posts=('record_id', 'count'),
        avg_visits=('attributed_store_visits', 'mean'),
        visit_rate=('attributed_store_visits', lambda s: (s > 0).mean()),
        clicks=('booking_link_clicks', 'sum'),
        visits=('attributed_store_visits', 'sum'),
        avg_revenue=('estimated_attributed_revenue_ntd', 'mean'))
    g['conversion'] = g['visits'] / g['clicks'].where(g['clicks'] > 0)
    if dim not in ('posting_hour', 'discount_pct', 'paid_promotion'):
        g = g.sort_values('avg_visits', ascending=False)
    cats = [str(i) for i in g.index]
    if dim == 'paid_promotion':
        cats = ['未付費' if c == '0' else '付費' for c in cats]
    return {'dimension': dim, 'label': DIMENSIONS[dim], 'categories': cats,
            'posts': g['posts'].astype(int).tolist(),
            'avg_visits': g['avg_visits'].round(3).tolist(),
            'visit_rate': g['visit_rate'].round(3).tolist(),
            'conversion': g['conversion'].fillna(0).round(3).tolist(),
            'avg_revenue': g['avg_revenue'].round(0).tolist()}


def heatmap_weekday_hour(df: pd.DataFrame) -> dict:
    hours = list(range(9, 22))
    g = df.groupby(['weekday', 'posting_hour'])['attributed_store_visits'].mean()
    data = []
    for wi, w in enumerate(WEEKDAYS):
        for hi, h in enumerate(hours):
            v = g.get((w, h))
            data.append([hi, wi, None if v is None or pd.isna(v) else round(float(v), 3)])
    vals = [d[2] for d in data if d[2] is not None]
    return {'hours': hours, 'weekdays': WEEKDAYS, 'data': data,
            'max': max(vals) if vals else 1}


def options(df: pd.DataFrame) -> dict:
    """表單選項。"""
    salons = (df[['salon_id', 'salon_name']].drop_duplicates().sort_values('salon_id')
              .to_dict('records'))
    return {
        'salons': salons,
        'platforms': sorted(df['platform'].unique().tolist()),
        'content_types': sorted(df['content_type'].unique().tolist()),
        'topics': sorted(df['topic'].unique().tolist()),
        'cta_types': sorted(df['cta_type'].unique().tolist()),
        'weekdays': WEEKDAYS,
        'date_min': df['publish_date'].min().strftime('%Y-%m-%d') if len(df) else '',
        'date_max': df['publish_date'].max().strftime('%Y-%m-%d') if len(df) else '',
    }
