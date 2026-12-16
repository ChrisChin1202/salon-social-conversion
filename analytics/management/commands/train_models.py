import time

from django.core.management.base import BaseCommand, CommandError

from analytics.services import data_loader, training


class Command(BaseCommand):
    help = '訓練所有模型（4 演算法 × 2 情境 × 2 任務），產出 artifacts/'

    def add_arguments(self, parser):
        parser.add_argument('--cutoff', default=None, help='時間切分日 (YYYY-MM-DD)')

    def handle(self, *args, **opts):
        df = data_loader.get_dataframe()
        if df.empty:
            raise CommandError('資料庫無資料，請先執行 python manage.py import_posts')
        t = time.time()
        out = training.train_all(df, cutoff=opts['cutoff'], log=self.stdout.write)
        self.stdout.write(self.style.SUCCESS(
            f"完成 {len(out['runs'])} 個模型，train {out['n_train']} / test {out['n_test']}，"
            f'耗時 {time.time() - t:.1f}s'))
