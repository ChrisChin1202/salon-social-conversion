"""欄位分類、衍生特徵、前處理與時間切分。"""
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# 發布前可知
PRE_CAT = ['salon_id', 'weekday', 'platform', 'content_type', 'topic', 'cta_type']
PRE_NUM = ['is_weekend', 'posting_hour', 'video_length_sec', 'paid_promotion',
           'discount_pct', 'month', 'is_video', 'has_discount']
# 發布後中間指標
POST_NUM = ['reach', 'video_views', 'engagement', 'profile_visits', 'booking_link_clicks']
# 結果欄位（絕不可當特徵）
OUTCOMES = ['booking_inquiries', 'bookings', 'attributed_store_visits',
            'conversion_rate_click_to_visit', 'estimated_attributed_revenue_ntd']
TARGET_REG = 'attributed_store_visits'
TARGET_CLF = 'has_visit'

FEATURE_LABELS = {
    'salon_id': '髮廊', 'weekday': '星期', 'platform': '平台', 'content_type': '內容形式',
    'topic': '主題', 'cta_type': 'CTA', 'is_weekend': '週末', 'posting_hour': '發布時段',
    'video_length_sec': '影片長度', 'paid_promotion': '付費推廣', 'discount_pct': '折扣%',
    'month': '月份', 'is_video': '是否影片', 'has_discount': '有折扣', 'reach': '觸及',
    'video_views': '觀看', 'engagement': '互動', 'profile_visits': '檔案瀏覽',
    'booking_link_clicks': '預約點擊',
}


def feature_columns(scenario: str) -> tuple[list[str], list[str]]:
    if scenario == 'pre':
        return PRE_CAT, PRE_NUM
    if scenario == 'post':
        return PRE_CAT, PRE_NUM + POST_NUM
    raise ValueError(scenario)


def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if 'publish_date' in df:
        df['month'] = pd.to_datetime(df['publish_date']).dt.month
    df['is_video'] = (df['video_length_sec'] > 0).astype(int)
    df['has_discount'] = (df['discount_pct'] > 0).astype(int)
    if TARGET_REG in df:
        df[TARGET_CLF] = (df[TARGET_REG] > 0).astype(int)
    return df


def build_preprocessor(scenario: str) -> ColumnTransformer:
    cat, num = feature_columns(scenario)
    return ColumnTransformer([
        ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), cat),
        ('num', StandardScaler(), num),
    ])


def time_split(df: pd.DataFrame, cutoff: str):
    df = df.sort_values('publish_date')
    cut = pd.to_datetime(cutoff)
    return df[df['publish_date'] < cut].copy(), df[df['publish_date'] >= cut].copy()


def get_xy(df: pd.DataFrame, scenario: str, task: str):
    cat, num = feature_columns(scenario)
    y = df[TARGET_CLF] if task == 'clf' else df[TARGET_REG]
    return df[cat + num], y
