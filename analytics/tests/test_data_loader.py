from analytics.models import Post
from analytics.services import data_loader


def test_load_shape(raw_df):
    assert raw_df.shape == (2400, 25)
    assert raw_df['record_id'].is_unique


def test_validate_passes(raw_df):
    assert data_loader.validate(raw_df) == []


def test_validate_detects_bad_formula(raw_df):
    bad = raw_df.copy()
    bad.loc[0, 'estimated_attributed_revenue_ntd'] += 999
    bad.loc[1, 'booking_link_clicks'] = 0
    issues = data_loader.validate(bad)
    assert any('營收' in i for i in issues)
    assert any('booking_link_clicks' in i for i in issues)


def test_import_idempotent(db, raw_df):
    data_loader.import_to_db(raw_df)
    data_loader.import_to_db(raw_df)
    assert Post.objects.count() == 2400


def test_filters(db):
    df = data_loader.get_dataframe({'platform': ['TikTok'], 'date_from': '2025-01-01'})
    assert set(df['platform']) == {'TikTok'}
    assert df['publish_date'].min().year >= 2025
