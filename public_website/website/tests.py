from datetime import date, timedelta
from unittest.mock import patch
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from .captcha import CAPTCHA_SESSION_KEY
from .models import (
    Branch,
    CertificateRecord,
    Inquiry,
    LegalPolicy,
    NoticeAnnouncement,
    OfferPromotion,
    Service,
    ServiceCategory,
    TeamMember,
    Testimonial,
)


class PublicWebsiteTests(TestCase):
    def setUp(self):
        self.cat_active = ServiceCategory.objects.create(
            name='Document Services',
            slug='document-services',
            is_active=True,
        )
        self.cat_inactive = ServiceCategory.objects.create(
            name='Hidden Category',
            slug='hidden-category',
            is_active=False,
        )
        self.svc_featured = Service.objects.create(
            category=self.cat_active,
            name='PAN Card Services',
            slug='pan-card-services',
            short_description='Apply for a new PAN card or request corrections.',
            is_featured=True,
            is_active=True,
        )
        Service.objects.create(
            category=self.cat_active,
            name='Inactive Service',
            slug='inactive-service',
            short_description='Should not appear publicly.',
            is_featured=True,
            is_active=False,
        )
        NoticeAnnouncement.objects.create(
            label='Update',
            title='Active Notice',
            summary='Published notice.',
            is_active=True,
        )
        NoticeAnnouncement.objects.create(
            label='Expired',
            title='Old Notice',
            summary='Expired notice.',
            expires_at=timezone.now() - timedelta(days=1),
            is_active=True,
        )
        OfferPromotion.objects.create(
            label='Offer',
            title='Active Offer',
            description='Published offer.',
            is_active=True,
        )
        Testimonial.objects.create(
            customer_name='Consented User',
            location='Gurugram',
            quote='Helpful service.',
            has_consent=True,
            is_active=True,
        )
        Testimonial.objects.create(
            customer_name='No Consent User',
            location='Delhi',
            quote='Should remain hidden.',
            has_consent=False,
            is_active=True,
        )
        TeamMember.objects.create(
            name='Approved Member',
            designation='Advisor',
            has_publish_consent=True,
            is_active=True,
        )
        TeamMember.objects.create(
            name='Unconsented Member',
            designation='Staff',
            has_publish_consent=False,
            is_active=True,
        )
        Branch.objects.create(
            name='Gurugram Centre',
            address_line='Shop No. 4, Om Vihar Road',
            city='Gurugram',
            state='Haryana',
            is_active=True,
        )

    def test_public_pages_render_200(self):
        for path in ('/', '/about/', '/services/', '/contact/', '/verify-certificate/', '/robots.txt', '/sitemap.xml'):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f'Expected 200 for {path}')

    def test_home_api_filters_inactive_expired_and_unconsented(self):
        res = self.client.get('/api/home/')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data['featured_services']), 1)
        self.assertEqual(data['featured_services'][0]['name'], 'PAN Card Services')
        self.assertEqual(len(data['notices']), 1)
        self.assertEqual(data['notices'][0]['title'], 'Active Notice')
        self.assertEqual(len(data['offers']), 1)
        self.assertEqual(len(data['testimonials']), 1)
        self.assertEqual(data['testimonials'][0]['customer_name'], 'Consented User')

    def test_about_api_filters_team_consent(self):
        res = self.client.get('/api/about/')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data['team']), 1)
        self.assertEqual(data['team'][0]['name'], 'Approved Member')

    def test_legal_policy_hides_unapproved_drafts(self):
        LegalPolicy.objects.create(
            slug='privacy-policy',
            title='Privacy Policy',
            body_html='<p>[Insert complete address]</p>',
            is_approved=False,
            is_published=True,
        )
        res = self.client.get('/privacy-policy/')
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, '[Insert complete address]')
        self.assertContains(res, 'Document Pending Approval')

    def test_inquiry_requires_valid_server_captcha_and_stores_in_db(self):
        # Generate real server CAPTCHA
        self.client.get('/api/captcha/')
        session = self.client.session
        code = session[CAPTCHA_SESSION_KEY]['code']

        # Invalid CAPTCHA fails
        bad_res = self.client.post(
            '/api/inquiries/',
            data={
                'full_name': 'Aarav Kumar',
                'mobile_number': '9876543210',
                'email': 'aarav@example.com',
                'service_category_id': self.cat_active.id,
                'message': 'Need help with PAN card application.',
                'privacy_consent': True,
                'captcha_code': 'WRONG',
            },
            content_type='application/json',
        )
        self.assertEqual(bad_res.status_code, 400)
        self.assertEqual(Inquiry.objects.count(), 0)

        # Regenerate CAPTCHA after failed attempt consumed it
        self.client.get('/api/captcha/')
        code = self.client.session[CAPTCHA_SESSION_KEY]['code']

        with patch('website.api_views._dispatch_inquiry_email_async') as mock_dispatch:
            good_res = self.client.post(
                '/api/inquiries/',
                data={
                    'full_name': 'Aarav Kumar',
                    'mobile_number': '9876543210',
                    'email': 'aarav@example.com',
                    'service_category_id': self.cat_active.id,
                    'message': 'Need help with PAN card application.',
                    'privacy_consent': True,
                    'captcha_code': code,
                },
                content_type='application/json',
            )
        self.assertEqual(good_res.status_code, 201)
        payload = good_res.json()
        self.assertTrue(payload['ok'])
        self.assertTrue(payload['reference_id'].startswith('UPAY-INQ-'))
        self.assertEqual(Inquiry.objects.count(), 1)
        mock_dispatch.assert_called_once()

    @override_settings(
        RESEND_API_KEY='re_test_mock_key',
        RESEND_FROM_EMAIL='UPAY SERVICES <noreply@upayservices.com>',
        INQUIRY_NOTIFICATION_EMAILS=['care@upayservices.com'],
    )
    def test_inquiry_resend_alert_escapes_html_and_marks_sent(self):
        from website.api_views import send_inquiry_notification_email

        inq = Inquiry.objects.create(
            reference_id='UPAY-INQ-20261221-TEST01',
            full_name='Riya <script>alert(1)</script>',
            mobile_number='9876543210',
            email='riya@example.com',
            service_category=self.cat_active,
            service_name_snapshot=self.cat_active.name,
            message='Need <img src=x> help',
            privacy_consent=True,
        )
        with patch('website.api_views.resend') as mock_resend:
            sent = send_inquiry_notification_email(
                inquiry_id=inq.id,
                reference_id=inq.reference_id,
                full_name=inq.full_name,
                mobile_number=inq.mobile_number,
                service_name=inq.service_name_snapshot,
                message_text=inq.message,
                customer_email=inq.email,
            )
        self.assertTrue(sent)
        mock_resend.Emails.send.assert_called_once()
        sent_payload = mock_resend.Emails.send.call_args[0][0]
        self.assertEqual(sent_payload['to'], ['care@upayservices.com'])
        self.assertEqual(sent_payload['from'], 'UPAY SERVICES <noreply@upayservices.com>')
        self.assertEqual(sent_payload['reply_to'], 'riya@example.com')
        self.assertNotIn('<script>', sent_payload['html'])
        self.assertIn('&lt;script&gt;', sent_payload['html'])
        inq.refresh_from_db()
        self.assertTrue(inq.notification_sent)

        # Missing RESEND_API_KEY fails safely without raising or marking notification_sent
        inq2 = Inquiry.objects.create(
            reference_id='UPAY-INQ-20261221-TEST02',
            full_name='Anil',
            mobile_number='9876543211',
            service_category=self.cat_active,
            service_name_snapshot=self.cat_active.name,
            message='Hello',
            privacy_consent=True,
        )
        with override_settings(RESEND_API_KEY=''):
            sent2 = send_inquiry_notification_email(
                inquiry_id=inq2.id,
                reference_id=inq2.reference_id,
                full_name=inq2.full_name,
                mobile_number=inq2.mobile_number,
                service_name=inq2.service_name_snapshot,
                message_text=inq2.message,
            )
        self.assertFalse(sent2)
        inq2.refresh_from_db()
        self.assertFalse(inq2.notification_sent)

    def test_all_11_http_error_pages_return_exact_status_codes(self):
        codes = [400, 401, 403, 404, 405, 408, 429, 500, 502, 503, 504]
        for code in codes:
            res = self.client.get(f'/errors/{code}/')
            self.assertEqual(res.status_code, code)
            self.assertContains(res, f'HTTP {code}', status_code=code)

        # Non-existent route returns 404 with designed page
        res_404 = self.client.get('/this-route-does-not-exist/')
        self.assertEqual(res_404.status_code, 404)
        self.assertContains(res_404, 'Oops! Page Not Found', status_code=404)

    def test_published_legal_policies_render_seo_and_sitemap(self):
        # Default draft command must NEVER auto-publish unresolved drafts
        call_command('publish_legal_policies')
        for slug, _ in LegalPolicy.SLUG_CHOICES:
            pol = LegalPolicy.objects.get(slug=slug)
            self.assertFalse(pol.is_approved)
            self.assertFalse(pol.is_published)

        with self.assertRaises(CommandError):
            call_command('publish_legal_policies', '--publish')

        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command('publish_legal_policies', '--publish')

        # Placeholder-free explicitly approved policies render publicly & appear in sitemap
        clean_policies = [
            ('privacy-policy', 'Privacy Policy', '/privacy-policy/', '<p>Official verified privacy policy body.</p>'),
            ('terms', 'Terms &amp; Conditions', '/terms/', '<p>Official verified terms of service.</p>'),
            ('disclaimer', 'Disclaimer', '/disclaimer/', '<p>Official verified disclaimer content.</p>'),
            ('cookie-policy', 'Cookie Policy', '/cookie-policy/', '<p>Official verified cookie policy details.</p>'),
            ('refund-policy', 'Refund &amp; Cancellation Policy', '/refund-policy/', '<p>Official verified refund rules.</p>'),
        ]
        for slug, title, _path, body in clean_policies:
            LegalPolicy.objects.update_or_create(
                slug=slug,
                defaults={
                    'title': title.replace('&amp;', '&'),
                    'body_html': body,
                    'effective_date': date(2026, 12, 1),
                    'is_approved': True,
                    'is_published': True,
                },
            )

        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        sitemap = self.client.get('/sitemap.xml')
        self.assertEqual(sitemap.status_code, 200)

        for _slug, heading, path, body in clean_policies:
            self.assertContains(home, f'href="{path}"')
            self.assertContains(sitemap, path)
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, heading)
            self.assertContains(res, body)
            self.assertNotContains(res, 'Document Pending Approval')
            self.assertContains(res, '<meta name="robots" content="index, follow">')

    def test_certificate_svg_preview_security_template_and_xml_escaping(self):
        cert_valid = CertificateRecord.objects.create(
            certificate_number='UPAY-CERT-2026-001',
            recipient_name='Aarav <script>alert(1)</script> & "Team"',
            certificate_type='Internship Certificate',
            category='intern',
            role_or_designation='Digital Ops Intern',
            department='Operations',
            issue_date=date(2025, 1, 15),
            issuing_organization='UPAY SERVICES',
            status='valid',
            is_public_verifiable=True,
        )
        cert_revoked = CertificateRecord.objects.create(
            certificate_number='UPAY-CERT-2026-REV',
            recipient_name='Revoked Person',
            certificate_type='Employee Certificate',
            category='employee',
            issue_date=date(2026, 2, 1),
            status='revoked',
            is_public_verifiable=True,
        )
        cert_private = CertificateRecord.objects.create(
            certificate_number='UPAY-CERT-2026-PRV',
            recipient_name='Private Person',
            certificate_type='Experience Letter',
            category='experience',
            issue_date=date(2026, 2, 1),
            status='valid',
            is_public_verifiable=False,
        )

        # Valid public certificate returns dynamic SVG with strict headers and escaped XML (even with Accept: image/svg+xml)
        res = self.client.get(
            f'/api/certificates/preview/?number={cert_valid.certificate_number}',
            HTTP_ACCEPT='image/svg+xml',
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('image/svg+xml', res['Content-Type'])
        cap_svg = self.client.get('/api/captcha/?format=svg', HTTP_ACCEPT='image/svg+xml')
        self.assertEqual(cap_svg.status_code, 200)
        self.assertIn('image/svg+xml', cap_svg['Content-Type'])
        self.assertIn('no-store', res['Cache-Control'])
        self.assertIn('private', res['Cache-Control'])
        self.assertEqual(res['X-Content-Type-Options'], 'nosniff')
        svg = res.content.decode('utf-8')
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', svg)
        self.assertNotIn('<script>', svg)
        self.assertIn('UPAY-CERT-2026-001', svg)
        self.assertIn('SCAN TO VERIFY', svg)
        self.assertIn('translate(-913.771, 0)', svg)
        self.assertNotIn('AREAS OF TRAINING', svg)
        self.assertNotIn('Nandini Kumari', svg)

        # Existing/older record picks up updated template dynamically
        with patch(
            'website.certificate_template._load_prepared_certificate_xml',
            return_value='<svg><text>{certificate_number}</text><text>{recipient_name}</text>{qr_code_svg}<text>UPDATED_TEMPLATE_V2</text></svg>',
        ):
            res_updated = self.client.get(f'/api/certificates/preview/?number={cert_valid.certificate_number}')
            self.assertEqual(res_updated.status_code, 200)
            self.assertIn('UPDATED_TEMPLATE_V2', res_updated.content.decode('utf-8'))

        # Verify page auto-lookup receives valid certificate JSON payload
        v_res = self.client.get(f'/api/certificates/verify/?number={cert_valid.certificate_number}')
        self.assertEqual(v_res.status_code, 200)
        self.assertEqual(v_res.json()['certificate']['certificate_number'], 'UPAY-CERT-2026-001')

        # Revoked and non-public certificates cannot be publicly previewed
        rev_res = self.client.get(f'/api/certificates/preview/?number={cert_revoked.certificate_number}')
        self.assertEqual(rev_res.status_code, 403)
        self.assertNotIn('Revoked Person', rev_res.content.decode('utf-8'))

        prv_res = self.client.get(f'/api/certificates/preview/?number={cert_private.certificate_number}')
        self.assertEqual(prv_res.status_code, 404)
        self.assertNotIn('Private Person', prv_res.content.decode('utf-8'))

    def test_seed_test_preview_guard_and_idempotency(self):
        with override_settings(DEBUG=True):
            call_command('seed_test_preview')
            call_command('seed_test_preview')
        self.assertEqual(CertificateRecord.objects.filter(certificate_number='UPAY-TEST-INT-2026-001').count(), 1)
        cert = CertificateRecord.objects.get(certificate_number='UPAY-TEST-INT-2026-001')
        self.assertIn('TEST ONLY', cert.recipient_name)

        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command('seed_test_preview')

        with patch.dict('os.environ', {'DJANGO_ENV': 'production'}):
            with self.assertRaises(CommandError):
                call_command('seed_test_preview')

    def test_priority_pages_rendered_html_seo_canonical_schema_and_robots(self):
        detail_svc = Service.objects.create(
            category=self.cat_active,
            name='Aadhaar Address Update Help',
            slug='aadhaar-address-update-help',
            short_description='Guided assistance for Aadhaar demographic and address update applications.',
            has_detail_page=True,
            is_active=True,
        )

        pages = [
            ('/', 'UPAY SERVICES | Document &amp; Online Services', 'Organization'),
            ('/track/', 'Track Application | UPAY SERVICES', 'WebPage'),
            ('/services/', 'Our Services | UPAY SERVICES', 'CollectionPage'),
            ('/contact/', 'Contact Us | UPAY SERVICES', 'ContactPage'),
            ('/about/', 'About Us | UPAY SERVICES', 'AboutPage'),
            (f'/services/{detail_svc.slug}/', f'{detail_svc.name} | UPAY SERVICES', '"@type": "Service"'),
        ]
        seen_titles = set()
        seen_descs = set()
        for path, expected_title, expected_schema in pages:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200)
            html = res.content.decode('utf-8')
            self.assertIn(f'<title>{expected_title}</title>', html)
            self.assertIn('<link rel="canonical" href="', html)
            self.assertIn('<meta property="og:title"', html)
            self.assertIn('<meta property="og:description"', html)
            self.assertIn('<meta property="og:url"', html)
            self.assertIn('<meta property="og:image"', html)
            self.assertIn(expected_schema, html)
            self.assertNotIn('No OTP Required', html)
            seen_titles.add(expected_title)
            # Extract description to ensure tracking doesn't share homepage description
            import re
            m = re.search(r'<meta name="description" content="([^"]+)"', html)
            self.assertIsNotNone(m)
            seen_descs.add(m.group(1))
        self.assertEqual(len(seen_titles), len(pages))
        self.assertEqual(len(seen_descs), len(pages))

        # Private tracking verification/status routes are noindex and omit No OTP badge
        from tracking.api_views import (
            SESSION_STEP1_APP,
            SESSION_VERIFIED_EXPIRY,
            SESSION_VERIFIED_RECORD,
        )
        session = self.client.session
        session[SESSION_STEP1_APP] = 'UPAY-2026-1'
        session[SESSION_VERIFIED_RECORD] = {'application_number': 'UPAY-2026-1', 'service_name': 'Demo', 'status': 'Open'}
        session[SESSION_VERIFIED_EXPIRY] = (timezone.now() + timedelta(minutes=10)).isoformat()
        session.save()
        for priv_path in ('/track/verify/', '/track/status/'):
            res_priv = self.client.get(priv_path)
            self.assertEqual(res_priv.status_code, 200)
            self.assertContains(res_priv, '<meta name="robots" content="noindex, nofollow">')
            self.assertNotContains(res_priv, 'No OTP Required')

        # Production domain canonicals, robots.txt, and sitemap.xml
        with override_settings(DEBUG=False, PUBLIC_WEBSITE_URL='https://upayservices.com'):
            home_prod = self.client.get('/', secure=True)
            self.assertContains(home_prod, '<link rel="canonical" href="https://upayservices.com/">')
            robots = self.client.get('/robots.txt', secure=True)
            self.assertContains(robots, 'Disallow: /track/status/')
            self.assertContains(robots, 'Sitemap: https://upayservices.com/sitemap.xml')
            sitemap = self.client.get('/sitemap.xml', secure=True)
            self.assertContains(sitemap, '<loc>https://upayservices.com/track/</loc>')
            self.assertNotContains(sitemap, '/track/status/')

    def test_custom_service_html_template_fallback_and_sitemap(self):
        import tempfile
        from pathlib import Path

        # 1. Service card without custom HTML and has_detail_page=False falls back to service_detail.html card details
        card_svc = Service.objects.create(
            category=self.cat_active,
            name='Passport Seva Help',
            slug='passport-seva-help',
            short_description='Guided assistance for fresh passport and renewal applications.',
            turnaround_note='Estimated 3-5 Working Days',
            has_detail_page=False,
            is_active=True,
        )
        fallback_res = self.client.get(f'/services/{card_svc.slug}/')
        self.assertEqual(fallback_res.status_code, 200)
        self.assertContains(fallback_res, 'Passport Seva Help')
        self.assertContains(fallback_res, 'Guided assistance for fresh passport and renewal applications.')
        self.assertContains(fallback_res, 'Estimated 3-5 Working Days')

        # 2. Dedicated <slug>.html inside templates/website/services/ takes priority when present
        with tempfile.TemporaryDirectory() as tpl_root:
            services_dir = Path(tpl_root) / 'website' / 'services'
            services_dir.mkdir(parents=True)
            (services_dir / f'{card_svc.slug}.html').write_text(
                '<!DOCTYPE html><html><body><h1>DEDICATED_CUSTOM_SERVICE_HTML</h1></body></html>',
                encoding='utf-8',
            )
            from django.conf import settings as dj_settings
            updated_tpl = [dict(t, DIRS=[tpl_root] + list(t.get('DIRS', []))) for t in dj_settings.TEMPLATES]
            with patch('website.views.CUSTOM_SERVICES_TEMPLATE_DIR', services_dir), \
                 override_settings(TEMPLATES=updated_tpl):
                custom_res = self.client.get(f'/services/{card_svc.slug}/')
                self.assertEqual(custom_res.status_code, 200)
                self.assertContains(custom_res, 'DEDICATED_CUSTOM_SERVICE_HTML')

                # Inactive service must still return 404 even if custom HTML exists
                card_svc.is_active = False
                card_svc.save()
                inactive_res = self.client.get(f'/services/{card_svc.slug}/')
                self.assertEqual(inactive_res.status_code, 404)

        # Reactivate and confirm sitemap automatically includes active services
        card_svc.is_active = True
        card_svc.save()
        sitemap_res = self.client.get('/sitemap.xml')
        self.assertEqual(sitemap_res.status_code, 200)
        self.assertContains(sitemap_res, f'/services/{card_svc.slug}/')
