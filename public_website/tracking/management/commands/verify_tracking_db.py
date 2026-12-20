from django.core.management.base import BaseCommand, CommandError
from django.db import connections


class Command(BaseCommand):
    help = (
        'Verify live read-only SELECT connectivity to the external BigRock tracking '
        'MySQL database (alias "tracking") without modifying data or running migrations.'
    )

    def handle(self, *args, **options):
        if 'tracking' not in connections:
            raise CommandError(
                'Database alias "tracking" is not configured. Check TRACKING_DB_HOST and TRACKING_DB_NAME in .env.'
            )

        conn = connections['tracking']
        try:
            with conn.cursor() as cursor:
                cursor.execute('SELECT VERSION()')
                version = cursor.fetchone()[0]

                cursor.execute('SELECT COUNT(*) FROM applications')
                total_rows = cursor.fetchone()[0]

                cursor.execute(
                    'SELECT `application_number`, `status`, `updated_on` '
                    'FROM applications ORDER BY `task_id` DESC LIMIT 1'
                )
                sample = cursor.fetchone()
        except Exception as exc:
            raise CommandError(
                f'External tracking database connection/SELECT failed ({exc.__class__.__name__}).'
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f'External tracking DB ("tracking") connected successfully: '
                f'MySQL {version}, applications table readable ({total_rows} row(s)).'
            )
        )
        if sample:
            app_no = str(sample[0] or '')
            masked = f'{app_no[:4]}****' if len(app_no) > 4 else '****'
            self.stdout.write(f'Latest sample row (masked): app={masked}, status={sample[1]}')
