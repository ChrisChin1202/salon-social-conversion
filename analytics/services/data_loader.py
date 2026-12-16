"""資料讀取、檢核與匯入。"""
from functools import lru_cache

import numpy as np
import pandas as pd

COLUMNS = [
    'record_id', 'salon_id', 'salon_name', 'publish_date', 'weekday', 'is_weekend',
    'platform', 'content_type', 'topic', 'cta_type', 'posting_hour', 'video_length_sec',
    'paid_promotion', 'discount_pct', 'reach', 'video_views', 'engagement',
    'profile_visits', 'booking_link_clicks', 'booking_inquiries', 'bookings',
    'attributed_store_visits', 'conversion_rate_click_to_visit',
    'avg_revenue_per_visit_ntd', 'estimated_attributed_revenue_ntd',
]
INT_COLS = [
    'is_weekend', 'posting_hour', 'video_length_sec', 'paid_promotion', 'discount_pct',
    'reach', 'video_views', 'engagement', 'profile_visits', 'booking_link_clicks',
    'booking_inquiries', 'bookings', 'attributed_store_visits',
    'avg_revenue_per_visit_ntd', 'estimated_attributed_revenue_ntd',
]
STR_COLS = ['record_id', 'salon_id', 'salon_name', 'weekday', 'platform',
            'content_type', 'topic', 'cta_type']


def load_excel(path, sheet='synthetic_data') -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet)
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f'缺少欄位: {sorted(missing)}')
    df = df[COLUMNS].copy()
    for c in STR_COLS:
        df[c] = df[c].astype(str)
    for c in INT_COLS:
        df[c] = df[c].astype(int)
    df['conversion_rate_click_to_visit'] = df['conversion_rate_click_to_visit'].astype(float)
    df['publish_date'] = pd.to_datetime(df['publish_date'])
    return df


def validate(df: pd.DataFrame) -> list[str]:
    """回傳檢核問題清單（空清單代表通過）。"""
    issues = []
    if df['record_id'].duplicated().any():
        issues.append('record_id 重複')
    if (df['booking_link_clicks'] < 1).any():
        issues.append('booking_link_clicks 有小於 1 的值')
    rate = df['attributed_store_visits'] / df['booking_link_clicks']
    bad = ~np.isclose(rate, df['conversion_rate_click_to_visit'], atol=1e-3)
    if bad.any():
        issues.append(f'轉化率公式不一致 {int(bad.sum())} 筆')
    rev = df['attributed_store_visits'] * df['avg_revenue_per_visit_ntd']
    bad = (rev - df['estimated_attributed_revenue_ntd']).abs() > 1
    if bad.any():
        issues.append(f'營收公式不一致 {int(bad.sum())} 筆')
    return issues


def import_to_db(df: pd.DataFrame) -> int:
    from analytics.models import Post
    objs = []
    for row in df.to_dict('records'):
        row = dict(row)
        row['publish_date'] = row['publish_date'].date()
        row['is_weekend'] = bool(row['is_weekend'])
        row['paid_promotion'] = bool(row['paid_promotion'])
        objs.append(Post(**row))
    Post.objects.all().delete()
    Post.objects.bulk_create(objs, batch_size=500)
    get_dataframe.cache_clear()
    return len(objs)


@lru_cache(maxsize=1)
def _all_posts() -> pd.DataFrame:
    from analytics.models import Post
    df = pd.DataFrame.from_records(Post.objects.all().values(*COLUMNS))
    if df.empty:
        return pd.DataFrame(columns=COLUMNS)
    df['publish_date'] = pd.to_datetime(df['publish_date'])
    df['is_weekend'] = df['is_weekend'].astype(int)
    df['paid_promotion'] = df['paid_promotion'].astype(int)
    return df


def get_dataframe(filters: dict | None = None) -> pd.DataFrame:
    df = _all_posts()
    if not filters:
        return df.copy()
    m = pd.Series(True, index=df.index)
    for key in ('salon_name', 'platform'):
        vals = filters.get(key)
        if vals:
            m &= df[key].isin(vals)
    if filters.get('date_from'):
        m &= df['publish_date'] >= pd.to_datetime(filters['date_from'])
    if filters.get('date_to'):
        m &= df['publish_date'] <= pd.to_datetime(filters['date_to'])
    return df[m].copy()


get_dataframe.cache_clear = _all_posts.cache_clear
