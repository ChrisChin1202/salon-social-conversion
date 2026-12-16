import pytest
from django.conf import settings

from analytics.services import data_loader, training


@pytest.fixture(scope='session')
def raw_df():
    return data_loader.load_excel(settings.DATA_FILE)


@pytest.fixture(scope='session')
def django_db_setup(django_db_setup, django_db_blocker, raw_df, tmp_path_factory):
    """整個測試 session 只匯入與訓練一次（artifacts 寫入暫存目錄）。"""
    settings.ARTIFACTS_DIR = tmp_path_factory.mktemp('artifacts')
    with django_db_blocker.unblock():
        data_loader.import_to_db(raw_df)
        pytest.train_out = training.train_all(data_loader.get_dataframe(), log=lambda *_: None)


@pytest.fixture
def trained(db):
    return pytest.train_out
