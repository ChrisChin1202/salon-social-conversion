import pandas as pd

from analytics.services import features


def test_pre_features_no_leakage():
    cat, num = features.feature_columns('pre')
    cols = set(cat + num)
    assert not cols & set(features.POST_NUM)
    assert not cols & set(features.OUTCOMES)
    assert 'record_id' not in cols


def test_post_features_no_outcomes():
    cat, num = features.feature_columns('post')
    assert not set(cat + num) & set(features.OUTCOMES)
    assert set(features.POST_NUM) <= set(num)


def test_time_split_ordered(raw_df):
    df = features.add_derived(raw_df)
    tr, te = features.time_split(df, '2026-01-01')
    assert tr['publish_date'].max() < te['publish_date'].min()
    assert len(tr) + len(te) == len(df)


def test_unknown_category_handled(raw_df):
    df = features.add_derived(raw_df)
    pre = features.build_preprocessor('pre')
    X, _ = features.get_xy(df, 'pre', 'clf')
    pre.fit(X)
    row = X.iloc[[0]].copy()
    row['platform'] = 'Threads'
    out = pre.transform(row)
    assert out.shape[1] == pre.transform(X.iloc[[0]]).shape[1]


def test_derived():
    df = pd.DataFrame({'publish_date': ['2024-03-05'], 'video_length_sec': [10], 'discount_pct': [0],
                       'attributed_store_visits': [2]})
    d = features.add_derived(df)
    assert d.loc[0, 'month'] == 3 and d.loc[0, 'is_video'] == 1
    assert d.loc[0, 'has_discount'] == 0 and d.loc[0, 'has_visit'] == 1
