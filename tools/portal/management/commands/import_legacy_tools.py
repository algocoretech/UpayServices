from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from portal.models import PortalTool
from portal.tool_storage import cleanup_tool_dir, commit_staged_tool, stage_local_html_file

LEGACY_TOOLS = [
    {
        'file': 'service-one.html',
        'slug': 'new-rent-agreement',
        'name': 'New Rent Agreement',
        'description': 'Offline rent agreement generator with printable landlord/tenant clauses and PDF export.',
        'icon': 'badge',
        'order': 1,
    },
    {
        'file': 'service-two.html',
        'slug': 'illiterate-affidavit',
        'name': 'Illiterate Affidavit',
        'description': 'Generate formatted illiterate declaration affidavits with instant PDF export.',
        'icon': 'receipt_long',
        'order': 2,
    },
    {
        'file': 'service-three.html',
        'slug': 'lost-card-affidavit',
        'name': 'Lost Card Affidavit',
        'description': 'Create lost card declaration affidavits with automatic PDF generation.',
        'icon': 'credit_card_off',
        'order': 3,
    },
    {
        'file': 'service-four.html',
        'slug': 'marriage-affidavit',
        'name': 'Marriage Affidavit',
        'description': 'Offline marriage affidavit generator with customizable applicant fields and PDF export.',
        'icon': 'favorite',
        'order': 4,
    },
    {
        'file': 'service-five.html',
        'slug': 'name-mismatch-family-id',
        'name': 'Name Mismatched in Family ID for Marriage',
        'description': 'Generate Family ID name mismatch affidavits for marriage registration.',
        'icon': 'family_restroom',
        'order': 5,
    },
    {
        'file': 'service-six.html',
        'slug': 'daily-closing-balance',
        'name': 'Closing (Daily Closing Balance)',
        'description': 'Daily closing cash, bank denominations, and reconciliation sheet exporter.',
        'icon': 'account_balance',
        'order': 6,
    },
    {
        'file': 'service-seven.html',
        'slug': 'rto-parivahan-forms',
        'name': 'RTO (Parivahan Forms & Affidavits)',
        'description': 'Parivahan RTO forms, affidavits, and print-ready vehicle documentation portal.',
        'icon': 'directions_car',
        'order': 7,
    },
    {
        'file': 'service-eight.html',
        'slug': 'birth-certificate-affidavits',
        'name': 'Birth Certificate Affidavits',
        'description': 'Bilingual English/Hindi birth certificate affidavit portal with stamp layout controls.',
        'icon': 'child_care',
        'order': 8,
    },
]


class Command(BaseCommand):
    help = 'Import the 8 legacy tools from tools/safe/ into standalone Tools storage.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source-dir',
            default='',
            help='Optional custom path to legacy HTML directory (defaults to tools/safe).',
        )
        parser.add_argument(
            '--overwrite',
            action='store_true',
            help='Refresh stored HTML package files for tools that already exist.',
        )

    def handle(self, *args, **options):
        src_arg = (options.get('source_dir') or '').strip()
        src_dir = Path(src_arg) if src_arg else (Path(settings.BASE_DIR) / 'safe')
        overwrite = bool(options.get('overwrite', False))

        if not src_dir.exists() or not src_dir.is_dir():
            self.stderr.write(self.style.WARNING(f'Legacy tools directory not found: {src_dir}'))
            return

        imported = 0
        updated = 0
        skipped = 0

        for spec in LEGACY_TOOLS:
            src_file = src_dir / spec['file']
            if not src_file.exists():
                self.stderr.write(self.style.WARNING(f'Skipped missing legacy file: {src_file}'))
                skipped += 1
                continue

            existing = PortalTool.objects.filter(slug=spec['slug']).first()
            if existing and not overwrite:
                skipped += 1
                continue

            staged = stage_local_html_file(src_file)
            try:
                final_rel = commit_staged_tool(staged['stage_dir'], spec['slug'])
            except Exception:
                cleanup_tool_dir(staged['stage_dir'])
                raise

            old_dir = existing.storage_dir if existing else ''
            if existing:
                existing.name = spec['name']
                existing.description = spec['description']
                existing.icon = spec['icon']
                existing.legacy_route = spec['file']
                existing.storage_dir = final_rel
                existing.entrypoint = staged['entrypoint']
                existing.package_type = 'html'
                existing.package_size_bytes = staged['total_bytes']
                existing.file_count = 1
                existing.display_order = spec['order']
                existing.save()
                if old_dir and old_dir != final_rel:
                    cleanup_tool_dir(old_dir)
                updated += 1
            else:
                PortalTool.objects.create(
                    name=spec['name'],
                    slug=spec['slug'],
                    description=spec['description'],
                    icon=spec['icon'],
                    legacy_route=spec['file'],
                    storage_dir=final_rel,
                    entrypoint=staged['entrypoint'],
                    package_type='html',
                    package_size_bytes=staged['total_bytes'],
                    file_count=1,
                    display_order=spec['order'],
                    is_active=True,
                )
                imported += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Legacy tools import complete: imported={imported}, updated={updated}, skipped={skipped}.'
            )
        )
