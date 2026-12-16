from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from analytics.services import data_loader


class Command(BaseCommand):
    help = '匯入 xlsx 貼文資料至資料庫（會先清空 Post）'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(settings.DATA_FILE))

    def handle(self, *args, **opts):
        try:
            df = data_loader.load_excel(opts['path'])
        except (FileNotFoundError, ValueError) as e:
            raise CommandError(str(e))
        issues = data_loader.validate(df)
        for i in issues:
            self.stdout.write(self.style.WARNING(f'檢核: {i}'))
        n = data_loader.import_to_db(df)
        self.stdout.write(self.style.SUCCESS(f'匯入 {n} 筆，檢核問題 {len(issues)} 項'))
