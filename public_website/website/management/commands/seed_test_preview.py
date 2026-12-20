import os
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from admin_api.models import Intern
from website.models import (
    CertificateRecord,
    FAQ,
    NoticeAnnouncement,
    OfferPromotion,
    Service,
    ServiceCategory,
    Testimonial,
)


class Command(BaseCommand):
    help = (
        'Idempotently seed clearly labelled TEST ONLY local preview data (intern, certificates, '
        'and sample website items). Strictly blocked when DEBUG=False or in production.'
    )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or os.environ.get('DJANGO_ENV', '').strip().lower() == 'production':
            raise CommandError(
                'Refusing to seed TEST ONLY demo data when DEBUG=False or DJANGO_ENV=production.'
            )

        # 1. TEST ONLY Intern (Admin HR view)
        intern, _ = Intern.objects.update_or_create(
            email='test-intern@example.invalid',
            defaults={
                'full_name': 'TEST ONLY — Sample Intern',
                'internship_role': 'Documentation Support Intern (TEST ONLY)',
                'college_course': 'TEST ONLY Sample Institute',
                'start_date': date(2026, 6, 1),
                'end_date': date(2026, 8, 31),
                'phone': '9000000002',
                'address': 'TEST ONLY Sample Address (Do not use in production)',
                'mentor_notes': 'TEST ONLY synthetic preview record for local QA.',
                'status': 'active',
            },
        )

        # 2. TEST ONLY Certificate Records (valid public, revoked public, valid private)
        cert_valid, _ = CertificateRecord.objects.update_or_create(
            certificate_number='UPAY-TEST-INT-2026-001',
            defaults={
                'recipient_name': 'TEST ONLY — Sample Intern',
                'certificate_type': 'Internship Completion Certificate (TEST ONLY)',
                'category': 'intern',
                'role_or_designation': 'Documentation Support Intern (TEST ONLY)',
                'department': 'Operations Preview',
                'start_date': date(2026, 6, 1),
                'completion_date': date(2026, 8, 31),
                'issue_date': date(2026, 9, 5),
                'issuing_organization': 'UPAY SERVICES',
                'remarks': 'TEST ONLY synthetic sample credential for local preview.',
                'status': 'valid',
                'is_public_verifiable': True,
            },
        )

        CertificateRecord.objects.update_or_create(
            certificate_number='UPAY-TEST-REV-2026-002',
            defaults={
                'recipient_name': 'TEST ONLY — Revoked Sample',
                'certificate_type': 'Employee Certificate (TEST ONLY — REVOKED)',
                'category': 'employee',
                'role_or_designation': 'Preview Associate (TEST ONLY)',
                'department': 'Sample Verification',
                'issue_date': date(2026, 9, 10),
                'issuing_organization': 'UPAY SERVICES',
                'remarks': 'TEST ONLY revoked credential for security verification.',
                'status': 'revoked',
                'is_public_verifiable': True,
            },
        )

        CertificateRecord.objects.update_or_create(
            certificate_number='UPAY-TEST-PRV-2026-003',
            defaults={
                'recipient_name': 'TEST ONLY — Private Sample',
                'certificate_type': 'Experience Letter (TEST ONLY — PRIVATE)',
                'category': 'experience',
                'role_or_designation': 'Preview Coordinator (TEST ONLY)',
                'department': 'Sample Operations',
                'issue_date': date(2026, 9, 12),
                'issuing_organization': 'UPAY SERVICES',
                'remarks': 'TEST ONLY non-public credential for visibility verification.',
                'status': 'valid',
                'is_public_verifiable': False,
            },
        )

        # 3. TEST ONLY Public Preview Content (clearly labelled)
        cat, _ = ServiceCategory.objects.update_or_create(
            slug='test-only-preview-services',
            defaults={
                'name': 'TEST ONLY — Preview Services',
                'description': 'TEST ONLY sample category for local preview.',
                'icon_name': 'description',
                'display_order': 99,
                'is_active': True,
            },
        )

        Service.objects.update_or_create(
            slug='test-only-document-preview',
            defaults={
                'category': cat,
                'name': 'TEST ONLY — Sample Document Service',
                'service_code': 'TEST-SVC-01',
                'short_description': '[TEST ONLY] Synthetic preview service entry for verifying public catalog and detail views.',
                'has_detail_page': True,
                'introduction': '[TEST ONLY] Placeholder local preview overview. Remove before production launch.',
                'eligibility': '[TEST ONLY] Sample eligibility item.',
                'required_documents': '[TEST ONLY] Sample document list.',
                'process_steps': '[TEST ONLY] Sample process step 1 -> step 2.',
                'cta_label': 'Preview Inquiry',
                'turnaround_note': 'TEST ONLY Preview',
                'is_featured': True,
                'display_order': 99,
                'is_active': True,
            },
        )

        NoticeAnnouncement.objects.update_or_create(
            title='TEST ONLY — Sample Notice',
            defaults={
                'label': 'TEST ONLY',
                'summary': 'TEST ONLY local preview announcement. Do not publish to production.',
                'status_label': 'TEST ONLY',
                'display_order': 99,
                'is_active': True,
            },
        )

        OfferPromotion.objects.update_or_create(
            title='TEST ONLY — Sample Promotion',
            defaults={
                'label': 'TEST ONLY',
                'description': 'TEST ONLY local preview offer card.',
                'validity_text': 'TEST ONLY Preview',
                'display_order': 99,
                'is_active': True,
            },
        )

        Testimonial.objects.update_or_create(
            customer_name='TEST ONLY — Sample Customer',
            defaults={
                'location': 'TEST ONLY City',
                'quote': 'TEST ONLY sample feedback card for local layout preview.',
                'rating': 5,
                'has_consent': True,
                'display_order': 99,
                'is_active': True,
            },
        )

        FAQ.objects.update_or_create(
            question='TEST ONLY — How do I preview sample test data locally?',
            defaults={
                'answer': 'TEST ONLY preview item created by manage.py seed_test_preview. Remove or mark inactive before go-live.',
                'page_scope': 'both',
                'display_order': 99,
                'is_active': True,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f'TEST ONLY preview seeded: Intern={intern.intern_code}, '
                f'Valid Cert={cert_valid.certificate_number}, Revoked=UPAY-TEST-REV-2026-002, Private=UPAY-TEST-PRV-2026-003'
            )
        )
