import io
import json
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
from PIL import Image

from django.conf import settings
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from django.utils import timezone

from tracking.db_router import ExternalTrackingRouter
from website.models import CertificateRecord, LegalPolicy, ServiceCategory

from .firebase_service import FirebaseVerificationError
from .auth_service import sha256_hex
from .models import (
    AdminAuditLog,
    AdminUserProfile,
    AnnualSequenceCounter,
    ApprovalRequest,
    CandidateDocument,
    CandidateLetter,
    Employee,
    Intern,
    LoginSession,
    LoginVerification,
    TrustedDevice,
)


def _extract_token_from_resend_call(mock_send):
    _, kwargs = mock_send.call_args
    url = kwargs['verify_url']
    return url.split('token=', 1)[1]


class AdminAuthAndRBACTests(TestCase):
    def setUp(self):
        cache.clear()
        self.super_admin = AdminUserProfile.objects.create(
            user_uid='uid-super-1',
            full_name='Super Admin',
            email='super@upayservices.com',
            role='super_admin',
            is_active=True,
        )
        self.admin_user = AdminUserProfile.objects.create(
            user_uid='uid-admin-1',
            full_name='Operations Admin',
            email='admin@upayservices.com',
            role='admin',
            is_active=True,
        )
        self.staff_user = AdminUserProfile.objects.create(
            user_uid='uid-staff-1',
            full_name='Desk Staff',
            email='staff@upayservices.com',
            role='staff',
            module_permissions={'customers': ['view', 'add'], 'dashboard': ['view']},
            is_active=True,
        )
        self.disabled_user = AdminUserProfile.objects.create(
            user_uid='uid-disabled-1',
            full_name='Disabled User',
            email='disabled@upayservices.com',
            role='staff',
            is_active=False,
        )

    def _login_user_via_trusted_flow(self, client, profile):
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': profile.user_uid,
                'email': profile.email,
                'email_verified': True,
                'name': profile.full_name,
            }
            res1 = client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res1.status_code, 200)
            self.assertEqual(res1.json()['status'], 'verification_required')
            token = _extract_token_from_resend_call(mock_mail)

            res2 = client.post(
                '/api/admin/auth/verify-link/',
                data=json.dumps({'token': token}),
                content_type='application/json',
            )
            self.assertEqual(res2.status_code, 200)
            self.assertEqual(res2.json()['status'], 'authenticated')
            return token

    def test_first_login_same_device_new_device_and_after_7_days(self):
        # 1. First login requires email verification and sets trusted-device cookie
        self._login_user_via_trusted_flow(self.client, self.super_admin)
        self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)

        # Logout (retains trusted device cookie)
        csrf = self.client.get('/api/admin/auth/csrf/').json()['csrfToken']
        out_res = self.client.post(
            '/api/admin/auth/logout/',
            data=json.dumps({'revoke_device': False}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(out_res.status_code, 200)

        # 2. Same trusted device login within 7 days succeeds without email verification
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': True,
                'name': self.super_admin.full_name,
            }
            res_same = self.client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res_same.status_code, 200)
            self.assertEqual(res_same.json()['status'], 'authenticated')
            mock_mail.assert_not_called()

        # 3. New browser/client has no trusted cookie -> requires verification
        other_client = self.client_class()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': True,
                'name': self.super_admin.full_name,
            }
            res_new = other_client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res_new.status_code, 200)
            self.assertEqual(res_new.json()['status'], 'verification_required')
            mock_mail.assert_called_once()

        # 4. After 7 days, same trusted device requires fresh verification
        TrustedDevice.objects.filter(user_uid='uid-super-1').update(
            last_verified_at=timezone.now() - timedelta(days=8)
        )
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': True,
                'name': self.super_admin.full_name,
            }
            res_7d = self.client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res_7d.status_code, 200)
            self.assertEqual(res_7d.json()['status'], 'verification_required')
            mock_mail.assert_called_once()

    def test_expired_reused_invalid_and_cross_browser_verification_links(self):
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': True,
                'name': self.super_admin.full_name,
            }
            self.client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake'}),
                content_type='application/json',
            )
            token = _extract_token_from_resend_call(mock_mail)

        # Invalid token
        bad = self.client.post(
            '/api/admin/auth/verify-link/',
            data=json.dumps({'token': 'not-a-valid-token'}),
            content_type='application/json',
        )
        self.assertEqual(bad.status_code, 400)

        # Link opened in DIFFERENT browser (no pending_challenge cookie)
        second_browser = self.client_class()
        cross = second_browser.post(
            '/api/admin/auth/verify-link/',
            data=json.dumps({'token': token}),
            content_type='application/json',
        )
        self.assertEqual(cross.status_code, 200)
        self.assertEqual(cross.json()['status'], 'verified_other_browser')
        self.assertFalse(cross.json()['same_browser'])
        # Second browser MUST NOT get session access
        self.assertEqual(second_browser.get('/api/admin/auth/me/').status_code, 401)

        # Reused link MUST fail
        reused = self.client.post(
            '/api/admin/auth/verify-link/',
            data=json.dumps({'token': token}),
            content_type='application/json',
        )
        self.assertEqual(reused.status_code, 400)

        # Original browser completes pending login
        status_res = self.client.get('/api/admin/auth/verification-status/')
        self.assertEqual(status_res.json()['status'], 'verified')
        comp_res = self.client.post('/api/admin/auth/complete-login/', data='{}', content_type='application/json')
        self.assertEqual(comp_res.status_code, 200)
        self.assertEqual(comp_res.json()['status'], 'authenticated')
        self.assertEqual(self.client.get('/api/admin/auth/me/').status_code, 200)

        # Expired link test
        other = self.client_class()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': self.admin_user.user_uid,
                'email': self.admin_user.email,
                'email_verified': True,
                'name': self.admin_user.full_name,
            }
            other.post('/api/admin/auth/login/', data=json.dumps({'id_token': 'fake'}), content_type='application/json')
            exp_token = _extract_token_from_resend_call(mock_mail)

        LoginVerification.objects.filter(token_hash=sha256_hex(exp_token)).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        exp_res = other.post(
            '/api/admin/auth/verify-link/',
            data=json.dumps({'token': exp_token}),
            content_type='application/json',
        )
        self.assertEqual(exp_res.status_code, 400)

    def test_unverified_email_unauthorized_and_disabled_accounts(self):
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            # Unverified email
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': False,
                'name': 'Super',
            }
            r1 = self.client.post('/api/admin/auth/login/', data=json.dumps({'id_token': 'x'}), content_type='application/json')
            self.assertEqual(r1.status_code, 403)

            # Unauthorized user not in AdminUserProfile
            mock_fb.return_value = {
                'uid': 'uid-stranger',
                'email': 'stranger@example.com',
                'email_verified': True,
                'name': 'Stranger',
            }
            r2 = self.client.post('/api/admin/auth/login/', data=json.dumps({'id_token': 'x'}), content_type='application/json')
            self.assertEqual(r2.status_code, 403)

            # Disabled admin account
            mock_fb.return_value = {
                'uid': self.disabled_user.user_uid,
                'email': self.disabled_user.email,
                'email_verified': True,
                'name': 'Disabled',
            }
            r3 = self.client.post('/api/admin/auth/login/', data=json.dumps({'id_token': 'x'}), content_type='application/json')
            self.assertEqual(r3.status_code, 403)

    def test_password_reset_device_revocation_and_expired_session(self):
        self._login_user_via_trusted_flow(self.client, self.super_admin)
        me = self.client.get('/api/admin/auth/me/').json()
        dev_id = me['trusted_devices'][0]['id']

        # Device revocation clears current device and session
        csrf = self.client.get('/api/admin/auth/csrf/').json()['csrfToken']
        rev = self.client.post(f'/api/admin/auth/devices/{dev_id}/revoke/', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(self.client.get('/api/admin/auth/me/').status_code, 401)

        # Re-login both Super Admin and Operations Admin to test scoped password-reset-ack
        self._login_user_via_trusted_flow(self.client, self.super_admin)
        admin_client = self.client_class()
        self._login_user_via_trusted_flow(admin_client, self.admin_user)

        # 1. Missing token (even with email in payload) MUST NOT revoke anything
        r_missing = self.client_class().post(
            '/api/admin/auth/password-reset-ack/',
            data=json.dumps({'email': self.super_admin.email}),
            content_type='application/json',
        )
        self.assertEqual(r_missing.status_code, 401)
        self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)
        self.assertEqual(LoginSession.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)

        # 2. Invalid / expired Firebase token MUST NOT revoke anything
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            mock_fb.side_effect = FirebaseVerificationError('Invalid Firebase ID token.', code='invalid_token')
            r_invalid = self.client_class().post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'bad-token', 'email': self.super_admin.email}),
                content_type='application/json',
            )
            self.assertEqual(r_invalid.status_code, 401)
        self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)

        # 3. Token for one admin cannot revoke another admin's sessions (mismatched session or spoofed email)
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            mock_fb.return_value = {
                'uid': self.admin_user.user_uid,
                'email': self.admin_user.email,
                'email_verified': True,
                'name': self.admin_user.full_name,
            }
            # Authenticated as super_admin, sending admin_user's token -> 403, neither revoked
            csrf_sa = self.client.get('/api/admin/auth/csrf/').json()['csrfToken']
            r_mismatch = self.client.post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'admin-token'}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(r_mismatch.status_code, 403)
            self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)
            self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-admin-1', is_active=True).count(), 1)

            # Unauthenticated caller with admin_user's token + super_admin's email in body -> revokes ONLY admin_user
            r_other_email = self.client_class().post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'admin-token', 'email': self.super_admin.email, 'user_uid': self.super_admin.user_uid}),
                content_type='application/json',
            )
            self.assertEqual(r_other_email.status_code, 200)
            self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-admin-1', is_active=True).count(), 0)
            self.assertEqual(LoginSession.objects.filter(user_uid='uid-admin-1', is_active=True).count(), 0)
            self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)
            self.assertEqual(LoginSession.objects.filter(user_uid='uid-super-1', is_active=True).count(), 1)

        # 4. Valid token for super_admin revokes ONLY super_admin's devices and sessions
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            mock_fb.return_value = {
                'uid': self.super_admin.user_uid,
                'email': self.super_admin.email,
                'email_verified': True,
                'name': self.super_admin.full_name,
            }
            csrf_sa = self.client.get('/api/admin/auth/csrf/').json()['csrfToken']
            r_ok = self.client.post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'super-token'}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(TrustedDevice.objects.filter(user_uid='uid-super-1', is_active=True).count(), 0)
        self.assertEqual(LoginSession.objects.filter(user_uid='uid-super-1', is_active=True).count(), 0)
        self.assertEqual(self.client.get('/api/admin/auth/me/').status_code, 401)

        # 5. Valid Firebase token for a non-admin UID returns 200 without revealing non-admin status
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            mock_fb.return_value = {
                'uid': 'uid-non-admin',
                'email': 'nobody@example.com',
                'email_verified': True,
                'name': 'Nobody',
            }
            r_non_admin = self.client_class().post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'non-admin-token'}),
                content_type='application/json',
            )
            self.assertEqual(r_non_admin.status_code, 200)

        # 6. Rate limiting (10/minute) enforced
        cache.clear()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb:
            mock_fb.return_value = {
                'uid': 'uid-non-admin',
                'email': 'nobody@example.com',
                'email_verified': True,
                'name': 'Nobody',
            }
            rate_client = self.client_class()
            for _ in range(10):
                res_lim = rate_client.post(
                    '/api/admin/auth/password-reset-ack/',
                    data=json.dumps({'id_token': 'non-admin-token'}),
                    content_type='application/json',
                )
                self.assertEqual(res_lim.status_code, 200)
            res_throttled = rate_client.post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'non-admin-token'}),
                content_type='application/json',
            )
            self.assertEqual(res_throttled.status_code, 429)

        # Expired session check
        self._login_user_via_trusted_flow(self.client, self.super_admin)
        LoginSession.objects.filter(user_uid='uid-super-1').update(expires_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.client.get('/api/admin/dashboard/summary/').status_code, 401)

    def test_rbac_protected_endpoints_approvals_uploads_and_crud(self):
        # Direct unauthenticated access blocked
        self.assertEqual(self.client.get('/api/admin/dashboard/summary/').status_code, 401)
        self.assertEqual(self.client.get('/api/admin/employees/').status_code, 401)

        # Staff user can view inquiries, cannot access employees or services
        staff_client = self.client_class()
        self._login_user_via_trusted_flow(staff_client, self.staff_user)
        self.assertEqual(staff_client.get('/api/admin/inquiries/').status_code, 200)
        self.assertEqual(staff_client.get('/api/admin/employees/').status_code, 403)
        self.assertEqual(staff_client.get('/api/admin/services/').status_code, 403)

        # Admin user can create category/service, but DELETE creates ApprovalRequest (202)
        admin_client = self.client_class()
        self._login_user_via_trusted_flow(admin_client, self.admin_user)
        csrf_a = admin_client.get('/api/admin/auth/csrf/').json()['csrfToken']
        self.assertEqual(admin_client.get('/api/admin/employees/').status_code, 403)

        cat_res = admin_client.post(
            '/api/admin/categories/',
            data=json.dumps({'name': 'Tax & GST', 'description': 'GST filings'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_a,
        )
        self.assertEqual(cat_res.status_code, 201)
        cat_id = cat_res.json()['data']['id']

        del_res = admin_client.delete(f'/api/admin/categories/{cat_id}/', HTTP_X_CSRFTOKEN=csrf_a)
        self.assertEqual(del_res.status_code, 202)
        self.assertTrue(del_res.json()['approval_required'])
        req_id = del_res.json()['request']['id']
        self.assertTrue(ServiceCategory.objects.filter(pk=cat_id).exists())

        # Super Admin approves deletion -> executes deletion + writes audit log
        super_client = self.client_class()
        self._login_user_via_trusted_flow(super_client, self.super_admin)
        csrf_s = super_client.get('/api/admin/auth/csrf/').json()['csrfToken']
        app_res = super_client.post(f'/api/admin/approvals/{req_id}/approve/', HTTP_X_CSRFTOKEN=csrf_s)
        self.assertEqual(app_res.status_code, 200)
        self.assertFalse(ServiceCategory.objects.filter(pk=cat_id).exists())
        self.assertTrue(AdminAuditLog.objects.exists())

        # Super Admin Employee, Intern, Certificate & LegalPolicy approval gate
        emp_res = super_client.post(
            '/api/admin/employees/',
            data=json.dumps({'full_name': 'Ravi Verma', 'designation': 'Analyst'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_s,
        )
        self.assertEqual(emp_res.status_code, 201)

        intern_res = super_client.post(
            '/api/admin/interns/',
            data=json.dumps({'full_name': 'Aarav Mehta', 'internship_role': 'Backend Intern'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_s,
        )
        self.assertEqual(intern_res.status_code, 201)

        # Legal policy draft with unresolved placeholder or missing effective date cannot be published
        draft_policy = LegalPolicy.objects.create(
            slug='privacy-policy',
            title='Privacy Policy',
            body_html='<p>Office address: [Insert complete address]</p>',
        )
        pol_bad = super_client.post(
            f'/api/admin/legal-policies/{draft_policy.id}/approve/',
            data=json.dumps({'is_approved': True, 'is_published': True}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_s,
        )
        self.assertEqual(pol_bad.status_code, 400)
        draft_policy.refresh_from_db()
        self.assertFalse(draft_policy.is_published)

        draft_policy.body_html = '<p>Verified official policy text.</p>'
        draft_policy.effective_date = date(2026, 12, 1)
        draft_policy.save()
        pol_app = super_client.post(
            f'/api/admin/legal-policies/{draft_policy.id}/approve/',
            data=json.dumps({'is_approved': True, 'is_published': True}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_s,
        )
        self.assertEqual(pol_app.status_code, 200)
        draft_policy.refresh_from_db()
        self.assertTrue(draft_policy.is_approved and draft_policy.is_published)

        # Valid image upload test (mocked Cloudinary signed upload)
        with override_settings(CLOUDINARY_URL='cloudinary://123456789012345:fake_test_secret_value@fake-upay-cloud'):
            with patch('admin_api.cloudinary_service.cloudinary.uploader.upload', side_effect=self._fake_cloudinary_upload):
                up_res = super_client.post(
                    '/api/admin/uploads/',
                    {'file': self._make_image('PNG', 'test.png', 'image/png'), 'folder': 'services'},
                    HTTP_X_CSRFTOKEN=csrf_s,
                )
        self.assertEqual(up_res.status_code, 201)
        up_json = up_res.json()
        self.assertTrue(up_json['url'].startswith('https://res.cloudinary.com/fake-upay-cloud/image/upload/'))
        self.assertIn('upay-services/production/services/', up_json['url'])
        self.assertTrue(up_json['public_id'].startswith('upay-services/production/services/'))

    def test_external_tracking_db_readonly_router_and_graceful_failure(self):
        router = ExternalTrackingRouter()
        self.assertFalse(router.allow_migrate('tracking', 'admin_api'))
        self.assertFalse(router.allow_migrate('tracking', 'tracking'))
        self.assertTrue(router.allow_migrate('default', 'admin_api'))

        super_client = self.client_class()
        self._login_user_via_trusted_flow(super_client, self.super_admin)

        # Mock healthy SELECT response
        with patch('admin_api.views.fetch_tracking_applications') as mock_fetch:
            mock_fetch.return_value = {
                'configured': True,
                'available': True,
                'records': [{'application_number': 'UPAY-1', 'client_mobile': '******3210', 'status': 'Open'}],
                'count': 1,
            }
            res_ok = super_client.get('/api/admin/tracking/applications/?q=UPAY')
            self.assertEqual(res_ok.status_code, 200)
            self.assertEqual(res_ok.json()['records'][0]['client_mobile'], '******3210')

        # Mock remote DB connection failure -> graceful 503 without exposing secrets
        with patch('admin_api.views.fetch_tracking_applications') as mock_fetch:
            mock_fetch.return_value = {
                'configured': True,
                'available': False,
                'records': [],
                'message': 'External tracking database is temporarily unreachable.',
            }
            res_err = super_client.get('/api/admin/tracking/applications/')
            self.assertEqual(res_err.status_code, 503)
            self.assertFalse(res_err.json()['ok'])

        # Verify fetch_tracking_applications resolves service/sub_service names & omits amount fields
        from admin_api.tracking_db import SAFE_TRACKING_COLUMNS, fetch_tracking_applications
        self.assertNotIn('cost', SAFE_TRACKING_COLUMNS)
        self.assertNotIn('received_amount', SAFE_TRACKING_COLUMNS)

        class FakeAdminTrackingCursor:
            def __init__(self):
                self.queries = []
                self._mode = 'rows'

            def execute(self, sql, params=None):
                self.queries.append((sql, params))
                self._mode = 'count' if 'COUNT(*)' in sql else 'rows'

            def fetchone(self):
                return (2,)

            def fetchall(self):
                return [
                    ('101', 'UPAY-101', 'Alice', '9876543210', 'rto', 'rto.parment', 'Open', 'UPI', 1, '2026-12-01', '2026-12-05', '2026-12-15'),
                    ('102', 'UPAY-102', 'Bob', '9876500000', '', '', 'Pending', 'Cash', 0, '2026-12-02', '2026-12-06', ''),
                ]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class FakeAdminTrackingConn:
            def __init__(self):
                self.last_cursor = None

            def cursor(self):
                self.last_cursor = FakeAdminTrackingCursor()
                return self.last_cursor

        fake_conn = FakeAdminTrackingConn()
        with patch('admin_api.tracking_db.connections', {'tracking': fake_conn}):
            res_data = fetch_tracking_applications(query='', limit=20, service_id='rto', page=1)

        self.assertTrue(res_data['available'])
        self.assertEqual(res_data['records'][0]['service_id'], 'rto')
        self.assertEqual(res_data['records'][0]['sub_service_id'], 'rto.parment')
        self.assertEqual(res_data['records'][0]['service_name'], 'RTO & Driving Licence Services')
        self.assertEqual(res_data['records'][0]['sub_service_name'], 'Permanent Driving Licence')
        self.assertNotIn('cost', res_data['records'][0])
        self.assertNotIn('received_amount', res_data['records'][0])
        self.assertNotIn('amount', res_data['records'][0])
        self.assertEqual(res_data['records'][1]['service_name'], 'Not available')
        self.assertEqual(res_data['records'][1]['sub_service_name'], 'Not available')

    def _make_image(self, fmt='PNG', name='test.png', content_type='image/png', size=(10, 10)):
        img_buf = io.BytesIO()
        Image.new('RGB', size, color='blue').save(img_buf, format=fmt)
        img_buf.seek(0)
        return SimpleUploadedFile(name, img_buf.read(), content_type=content_type)

    def _make_png(self, name='test.png'):
        return self._make_image('PNG', name, 'image/png')

    def _fake_cloudinary_upload(self, _file_obj, **kwargs):
        public_id = kwargs['public_id']
        delivery_type = kwargs.get('type', 'upload')
        cloud_name = kwargs.get('cloud_name', 'fake-upay-cloud')
        return {
            'public_id': public_id,
            'secure_url': f'https://res.cloudinary.com/{cloud_name}/image/{delivery_type}/v1700000000/{public_id}.png',
            'version': 1700000000,
            'format': 'png',
            'width': 10,
            'height': 10,
            'bytes': 128,
        }

    @override_settings(CLOUDINARY_URL='cloudinary://123456789012345:fake_test_secret_value@fake-upay-cloud')
    def test_file_upload_rbac_and_folder_authorization(self):
        with patch('admin_api.cloudinary_service.cloudinary.uploader.upload', side_effect=self._fake_cloudinary_upload) as mock_upload:
            # 1. Unauthenticated upload rejected
            unauth_res = self.client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'services'})
            self.assertEqual(unauth_res.status_code, 401)
            mock_upload.assert_not_called()

            # Staff user with granular permissions: gallery (view only), hero-faq (edit), customers (view, add)
            staff_user = AdminUserProfile.objects.create(
                user_uid='uid-staff-upload',
                full_name='Media Staff',
                email='mediastaff@upayservices.com',
                role='staff',
                module_permissions={
                    'gallery': ['view'],
                    'hero-faq': ['view', 'edit'],
                    'customers': ['view', 'add'],
                },
                is_active=True,
            )
            staff_client = self.client_class()
            self._login_user_via_trusted_flow(staff_client, staff_user)
            csrf_st = staff_client.get('/api/admin/auth/csrf/').json()['csrfToken']

            # 2. Staff without add/edit permission for module cannot upload directly
            for denied_folder in ('services', 'offers', 'gallery', 'admin_users', 'employees', 'interns'):
                r = staff_client.post(
                    '/api/admin/uploads/',
                    {'file': self._make_png(), 'folder': denied_folder},
                    HTTP_X_CSRFTOKEN=csrf_st,
                )
                self.assertEqual(r.status_code, 403, f'Expected 403 for {denied_folder}')

            # 3. Unknown / missing / bypass folders rejected with 400 (never falls back to 'general')
            for bad_folder in ('', 'general', 'unknown_folder', '../employees', 'customers'):
                r = staff_client.post(
                    '/api/admin/uploads/',
                    {'file': self._make_png(), 'folder': bad_folder},
                    HTTP_X_CSRFTOKEN=csrf_st,
                )
                self.assertEqual(r.status_code, 400, f'Expected 400 for {bad_folder!r}')

            # 4. Staff WITH edit permission on hero-faq CAN upload to 'hero'
            r_hero = staff_client.post(
                '/api/admin/uploads/',
                {'file': self._make_png(), 'folder': 'hero'},
                HTTP_X_CSRFTOKEN=csrf_st,
            )
            self.assertEqual(r_hero.status_code, 201)
            self.assertEqual(r_hero.json()['folder'], 'upay-services/production/hero')
            self.assertIn('/image/upload/', r_hero.json()['url'])
            self.assertIn('upay-services/production/hero/', r_hero.json()['url'])

            # 5. Profile-photo upload works for signed-in staff using authenticated delivery and PATCH /me/ updates only their own profile
            r_prof = staff_client.post(
                '/api/admin/uploads/',
                {'file': self._make_png(), 'folder': 'profile'},
                HTTP_X_CSRFTOKEN=csrf_st,
            )
            self.assertEqual(r_prof.status_code, 201)
            prof_json = r_prof.json()
            prof_url = prof_json['url']
            expected_prof_prefix = f'upay-services/production/profiles/{staff_user.user_code.lower()}'
            self.assertEqual(prof_json['folder'], expected_prof_prefix)
            self.assertEqual(prof_json['delivery_type'], 'authenticated')
            self.assertIn('/image/authenticated/s--', prof_url)
            self.assertIn(f'/{expected_prof_prefix}/', prof_url)
            self.assertLessEqual(len(prof_url), 200)

            me_patch = staff_client.patch(
                '/api/admin/auth/me/',
                data=json.dumps({
                    'photo_url': prof_url,
                    'user_uid': self.super_admin.user_uid,
                    'role': 'super_admin',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_st,
            )
            self.assertEqual(me_patch.status_code, 200)
            staff_user.refresh_from_db()
            self.super_admin.refresh_from_db()
            self.assertEqual(staff_user.photo_url, prof_url)
            self.assertEqual(staff_user.role, 'staff')
            self.assertEqual(self.super_admin.photo_url, '')

            # 6. Admin can upload to standard modules (services, admin_users), NOT Super Admin folders (employees, interns)
            admin_client = self.client_class()
            self._login_user_via_trusted_flow(admin_client, self.admin_user)
            csrf_ad = admin_client.get('/api/admin/auth/csrf/').json()['csrfToken']
            self.assertEqual(
                admin_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'services'}, HTTP_X_CSRFTOKEN=csrf_ad).status_code,
                201,
            )
            r_adm_users = admin_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'admin_users'}, HTTP_X_CSRFTOKEN=csrf_ad)
            self.assertEqual(r_adm_users.status_code, 201)
            self.assertEqual(r_adm_users.json()['delivery_type'], 'authenticated')
            self.assertEqual(
                admin_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'employees'}, HTTP_X_CSRFTOKEN=csrf_ad).status_code,
                403,
            )
            self.assertEqual(
                admin_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'interns'}, HTTP_X_CSRFTOKEN=csrf_ad).status_code,
                403,
            )

            # 7. Super Admin can upload to protected HR folders (employees, interns) using authenticated delivery
            super_client = self.client_class()
            self._login_user_via_trusted_flow(super_client, self.super_admin)
            csrf_sa = super_client.get('/api/admin/auth/csrf/').json()['csrfToken']
            r_emp = super_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'employees'}, HTTP_X_CSRFTOKEN=csrf_sa)
            self.assertEqual(r_emp.status_code, 201)
            self.assertEqual(r_emp.json()['delivery_type'], 'authenticated')
            self.assertIn('/image/authenticated/s--', r_emp.json()['url'])
            r_int = super_client.post('/api/admin/uploads/', {'file': self._make_png(), 'folder': 'interns'}, HTTP_X_CSRFTOKEN=csrf_sa)
            self.assertEqual(r_int.status_code, 201)
            self.assertEqual(r_int.json()['delivery_type'], 'authenticated')
            self.assertIn('/image/authenticated/s--', r_int.json()['url'])

    @override_settings(CLOUDINARY_URL='cloudinary://123456789012345:fake_test_secret_value@fake-upay-cloud')
    def test_cloudinary_upload_formats_validation_and_folder_mapping(self):
        super_client = self.client_class()
        self._login_user_via_trusted_flow(super_client, self.super_admin)
        csrf_sa = super_client.get('/api/admin/auth/csrf/').json()['csrfToken']

        with patch('admin_api.cloudinary_service.cloudinary.uploader.upload', side_effect=self._fake_cloudinary_upload) as mock_upload:
            # Allowed formats: PNG, JPG, JPEG, WebP
            allowed_samples = [
                ('PNG', 'photo.png', 'image/png'),
                ('JPEG', 'photo.jpg', 'image/jpeg'),
                ('JPEG', 'photo.jpeg', 'image/jpeg'),
                ('WEBP', 'photo.webp', 'image/webp'),
            ]
            for fmt, fname, ctype in allowed_samples:
                res = super_client.post(
                    '/api/admin/uploads/',
                    {'file': self._make_image(fmt, fname, ctype), 'folder': 'services'},
                    HTTP_X_CSRFTOKEN=csrf_sa,
                )
                self.assertEqual(res.status_code, 201, f'Expected 201 for {fname}: {res.content}')
                self.assertTrue(res.json()['url'].startswith('https://res.cloudinary.com/fake-upay-cloud/'))
                self.assertIn('public_id', res.json())
            self.assertEqual(mock_upload.call_count, 4)

            # Verify server-controlled mapping for all 12 allowed modules
            mock_upload.reset_mock()
            expected_folders = {
                'hero': ('upay-services/production/hero', 'upload'),
                'services': ('upay-services/production/services', 'upload'),
                'branches': ('upay-services/production/branches', 'upload'),
                'team': ('upay-services/production/team', 'upload'),
                'gallery': ('upay-services/production/gallery', 'upload'),
                'offers': ('upay-services/production/offers', 'upload'),
                'testimonials': ('upay-services/production/testimonials', 'upload'),
                'registrations': ('upay-services/production/registrations', 'upload'),
                'employees': ('upay-services/production/employees', 'authenticated'),
                'interns': ('upay-services/production/interns', 'authenticated'),
                'admin_users': ('upay-services/production/admin_users', 'authenticated'),
                'profile': (f'upay-services/production/profiles/{self.super_admin.user_code.lower()}', 'authenticated'),
            }
            for folder_key, (expected_path, expected_delivery) in expected_folders.items():
                res = super_client.post(
                    '/api/admin/uploads/',
                    {'file': self._make_png(), 'folder': folder_key},
                    HTTP_X_CSRFTOKEN=csrf_sa,
                )
                self.assertEqual(res.status_code, 201, f'Failed module {folder_key}: {res.content}')
                self.assertEqual(res.json()['folder'], expected_path)
                self.assertEqual(res.json()['delivery_type'], expected_delivery)
                call_kwargs = mock_upload.call_args.kwargs
                self.assertEqual(call_kwargs['asset_folder'], expected_path)
                self.assertEqual(call_kwargs['type'], expected_delivery)
                self.assertTrue(call_kwargs['public_id'].startswith(f'{expected_path}/'))
                self.assertEqual(call_kwargs['allowed_formats'], ['png', 'jpg', 'jpeg', 'webp'])

            # Rejected formats: SVG, PDF, GIF, corrupt, mismatches, oversized dimensions, wrong MIME
            mock_upload.reset_mock()
            gif_buf = io.BytesIO()
            Image.new('RGB', (10, 10), color='red').save(gif_buf, format='GIF')
            gif_bytes = gif_buf.getvalue()

            png_buf = io.BytesIO()
            Image.new('RGB', (10, 10), color='green').save(png_buf, format='PNG')
            png_bytes = png_buf.getvalue()

            rejected_samples = [
                SimpleUploadedFile('icon.svg', b'<svg xmlns="http://www.w3.org/2000/svg"></svg>', content_type='image/svg+xml'),
                SimpleUploadedFile('doc.pdf', b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n', content_type='application/pdf'),
                SimpleUploadedFile('anim.gif', gif_bytes, content_type='image/gif'),
                SimpleUploadedFile('disguised_gif.png', gif_bytes, content_type='image/png'),
                SimpleUploadedFile('disguised_png.jpg', png_bytes, content_type='image/jpeg'),
                SimpleUploadedFile('disguised_svg.webp', b'<svg></svg>', content_type='image/webp'),
                SimpleUploadedFile('bad_mime.png', png_bytes, content_type='image/svg+xml'),
                SimpleUploadedFile('corrupt.jpg', b'not-a-real-jpeg', content_type='image/jpeg'),
                SimpleUploadedFile('empty.png', b'', content_type='image/png'),
                self._make_image('PNG', 'too_wide.png', 'image/png', size=(8001, 2)),
            ]
            for bad_file in rejected_samples:
                bad_res = super_client.post(
                    '/api/admin/uploads/',
                    {'file': bad_file, 'folder': 'registrations'},
                    HTTP_X_CSRFTOKEN=csrf_sa,
                )
                self.assertEqual(bad_res.status_code, 400, f'Expected 400 for {bad_file.name}, got {bad_res.status_code}')
            mock_upload.assert_not_called()

            # Direct multipart uploads on /me/ and CRUD endpoints also reject non-allowed formats
            me_bad = super_client.patch(
                '/api/admin/auth/me/',
                data=encode_multipart(
                    BOUNDARY,
                    {'photo': SimpleUploadedFile('evil.svg', b'<svg></svg>', content_type='image/svg+xml')},
                ),
                content_type=MULTIPART_CONTENT,
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(me_bad.status_code, 400)
            crud_bad = super_client.post(
                '/api/admin/hero-slides/',
                {
                    'title': 'Bad Slide',
                    'image': SimpleUploadedFile('evil.pdf', b'%PDF-1.4\n', content_type='application/pdf'),
                },
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(crud_bad.status_code, 400)
            mock_upload.assert_not_called()

        # Cloudinary upload error returns 502 without leaking credentials
        with patch('admin_api.cloudinary_service.cloudinary.uploader.upload', side_effect=RuntimeError('upload err')):
            err_res = super_client.post(
                '/api/admin/uploads/',
                {'file': self._make_png(), 'folder': 'services'},
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(err_res.status_code, 502)
            self.assertNotIn('fake_test_secret_value', err_res.content.decode())

        # Missing CLOUDINARY_URL returns 503 cleanly
        with override_settings(CLOUDINARY_URL=''):
            cfg_res = super_client.post(
                '/api/admin/uploads/',
                {'file': self._make_png(), 'folder': 'services'},
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(cfg_res.status_code, 503)

    def test_admin_certificate_preview_permissions_and_headers(self):
        cert = CertificateRecord.objects.create(
            certificate_number='UPAY-TEST-ADM-2026-1',
            recipient_name='TEST ONLY — Intern Preview',
            certificate_type='Internship Certificate',
            category='intern',
            issue_date=date(2026, 12, 1),
            status='valid',
            is_public_verifiable=False,
        )

        # Unauthenticated rejected
        self.assertEqual(self.client.get(f'/api/admin/certificates/{cert.id}/preview/').status_code, 401)

        # Standard Admin rejected (SuperAdminOnly)
        admin_client = self.client_class()
        self._login_user_via_trusted_flow(admin_client, self.admin_user)
        self.assertEqual(admin_client.get(f'/api/admin/certificates/{cert.id}/preview/').status_code, 403)

        # Super Admin receives dynamic SVG with no-store headers without touching media/
        super_client = self.client_class()
        self._login_user_via_trusted_flow(super_client, self.super_admin)
        res = super_client.get(f'/api/admin/certificates/{cert.id}/preview/', HTTP_ACCEPT='image/svg+xml')
        self.assertEqual(res.status_code, 200)
        self.assertIn('image/svg+xml', res['Content-Type'])
        self.assertIn('no-store', res['Cache-Control'])
        self.assertIn('UPAY-TEST-ADM-2026-1', res.content.decode('utf-8'))


class ProvisionSuperAdminCommandTests(TestCase):
    def test_idempotent_super_admin_provisioning_and_guards(self):
        out = io.StringIO()
        with patch.dict('os.environ', {'SUPER_ADMIN_ALLOWED_EMAILS': ''}):
            with patch('admin_api.management.commands.provision_super_admin.get_firebase_user_by_email') as mock_get:
                mock_get.return_value = {
                    'uid': 'fb-uid-sa-1',
                    'email': 'owner@upayservices.com',
                    'email_verified': True,
                    'disabled': False,
                    'display_name': 'Owner Admin',
                }
                call_command('provision_super_admin', email='owner@upayservices.com', stdout=out)
                self.assertEqual(AdminUserProfile.objects.filter(email='owner@upayservices.com').count(), 1)
                sa = AdminUserProfile.objects.get(email='owner@upayservices.com')
                self.assertEqual(sa.user_uid, 'fb-uid-sa-1')
                self.assertEqual(sa.role, 'super_admin')
                self.assertTrue(sa.is_active)
                self.assertFalse(sa.user.has_usable_password())

                # Re-running must be idempotent (no duplicates)
                call_command('provision_super_admin', email='owner@upayservices.com', name='Updated Owner', stdout=out)
                self.assertEqual(AdminUserProfile.objects.filter(email='owner@upayservices.com').count(), 1)
                sa.refresh_from_db()
                self.assertEqual(sa.full_name, 'Updated Owner')

            # Rejects provisioning a second Super Admin email without --allow-additional
            with patch('admin_api.management.commands.provision_super_admin.get_firebase_user_by_email') as mock_get:
                mock_get.return_value = {
                    'uid': 'fb-uid-other',
                    'email': 'other@example.com',
                    'email_verified': True,
                    'disabled': False,
                    'display_name': 'Other',
                }
                with self.assertRaises(CommandError):
                    call_command('provision_super_admin', email='other@example.com', stdout=out)

            # Rejects unverified Firebase email
            AdminUserProfile.objects.all().delete()
            with patch('admin_api.management.commands.provision_super_admin.get_firebase_user_by_email') as mock_get:
                mock_get.return_value = {
                    'uid': 'fb-uid-unverified',
                    'email': 'unverified@upayservices.com',
                    'email_verified': False,
                    'disabled': False,
                    'display_name': 'Unverified',
                }
                with self.assertRaises(CommandError):
                    call_command('provision_super_admin', email='unverified@upayservices.com', stdout=out)
                self.assertEqual(AdminUserProfile.objects.count(), 0)

        # Rejects email not in SUPER_ADMIN_ALLOWED_EMAILS allowlist when set
        with patch.dict('os.environ', {'SUPER_ADMIN_ALLOWED_EMAILS': 'owner@upayservices.com'}):
            with self.assertRaises(CommandError):
                call_command('provision_super_admin', email='intruder@example.com', stdout=out)


class InternEmployeeCertificateLetterWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.super_admin = AdminUserProfile.objects.create(
            user_uid='uid-wf-super-1',
            full_name='Super Admin',
            email='wfsuper@upayservices.com',
            role='super_admin',
            is_active=True,
        )
        self.admin_user = AdminUserProfile.objects.create(
            user_uid='uid-wf-admin-1',
            full_name='Operations Admin',
            email='wfadmin@upayservices.com',
            role='admin',
            is_active=True,
        )

    def _login_user_via_trusted_flow(self, client, profile):
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': profile.user_uid,
                'email': profile.email,
                'email_verified': True,
                'name': profile.full_name,
            }
            res1 = client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res1.status_code, 200)
            token = _extract_token_from_resend_call(mock_mail)
            res2 = client.post(
                '/api/admin/auth/verify-link/',
                data=json.dumps({'token': token}),
                content_type='application/json',
            )
            self.assertEqual(res2.status_code, 200)

    def _csrf(self, client):
        return client.get('/api/admin/auth/csrf/').json()['csrfToken']

    def _png_bytes(self, target_min_bytes=128):
        buf = io.BytesIO()
        img = Image.new('RGBA', (24, 24), (9, 100, 191, 255))
        img.save(buf, format='PNG')
        raw = buf.getvalue()
        if target_min_bytes > len(raw):
            # Append harmless PNG padding chunk size simulation cleanly? No, Pillow Image check runs before size check only, wait size check is FIRST on raw file size!
            raw = raw + (b'0' * (target_min_bytes - len(raw)))
        return raw

    def test_intern_id_generation_yearly_reset_growth_and_readonly(self):
        sc = self.client_class()
        self._login_user_via_trusted_flow(sc, self.super_admin)
        csrf = self._csrf(sc)

        today = timezone.localdate()
        yy_full = today.year

        # Attempt to force a custom intern_code should be ignored; end_date optional; mentor_name saved
        r1 = sc.post(
            '/api/admin/interns/',
            data=json.dumps({
                'intern_code': 'HACK-999',
                'full_name': 'Priya Verma',
                'internship_role': 'Operations Intern',
                'mentor_name': 'Suraj Chauhan',
                'start_date': str(today - timedelta(days=30)),
                'end_date': None,
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(r1.status_code, 201)
        d1 = r1.json()['data']
        self.assertEqual(d1['intern_code'], f'{yy_full}01')
        self.assertEqual(d1['mentor_name'], 'Suraj Chauhan')
        self.assertIsNone(d1['end_date'])

        r2 = sc.post(
            '/api/admin/interns/',
            data=json.dumps({
                'full_name': 'Rohan Gupta',
                'internship_role': 'Accounts Intern',
                'mentor_name': 'Neha Sharma',
                'start_date': str(today - timedelta(days=10)),
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r2.json()['data']['intern_code'], f'{yy_full}02')

        # PATCH must not alter intern_code
        r_patch = sc.patch(
            f"/api/admin/interns/{d1['id']}/",
            data=json.dumps({'intern_code': 'CUSTOM-123', 'full_name': 'Priya K. Verma'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(r_patch.status_code, 200)
        self.assertEqual(r_patch.json()['data']['intern_code'], f'{yy_full}01')
        self.assertEqual(r_patch.json()['data']['full_name'], 'Priya K. Verma')

        # Sequence grows past 99 naturally (e.g. 99 -> 100 -> YYYY100) and resets in a different year
        AnnualSequenceCounter.objects.filter(scope='intern', year=yy_full).update(last_serial=99)
        s100 = AnnualSequenceCounter.next_serial(scope='intern', year=yy_full)
        self.assertEqual(f'{yy_full}{s100:02d}', f'{yy_full}100')
        prev_year_serial = AnnualSequenceCounter.next_serial(scope='intern', year=yy_full - 1)
        self.assertEqual(f'{yy_full - 1}{prev_year_serial:02d}', f'{yy_full - 1}01')

    def test_1mb_image_limit_and_private_candidate_documents(self):
        sc = self.client_class()
        self._login_user_via_trusted_flow(sc, self.super_admin)
        csrf_sa = self._csrf(sc)

        ac = self.client_class()
        self._login_user_via_trusted_flow(ac, self.admin_user)
        csrf_ad = self._csrf(ac)

        intern = Intern.objects.create(full_name='Doc Intern', internship_role='IT Intern')
        emp = Employee.objects.create(full_name='Doc Employee', designation='Analyst')

        # 1 MB + padding exceeds image limit on /api/admin/uploads/
        oversized_img = SimpleUploadedFile('big.png', self._png_bytes((1 * 1024 * 1024) + 100), content_type='image/png')
        up_big = sc.post('/api/admin/uploads/', {'file': oversized_img, 'folder': 'interns'}, HTTP_X_CSRFTOKEN=csrf_sa)
        self.assertEqual(up_big.status_code, 400)
        self.assertIn('1 MB', up_big.json()['message'])

        # 1 MB + padding image rejected on candidate documents too
        oversized_doc_img = SimpleUploadedFile('aadhaar.png', self._png_bytes((1 * 1024 * 1024) + 100), content_type='image/png')
        doc_big = sc.post(
            '/api/admin/candidate-documents/',
            {'owner_type': 'intern', 'owner_id': str(intern.id), 'document_type': 'aadhaar', 'file': oversized_doc_img},
            HTTP_X_CSRFTOKEN=csrf_sa,
        )
        self.assertEqual(doc_big.status_code, 400)
        self.assertIn('1 MB', doc_big.json()['message'])

        # Valid 2.5 MB PDF (< 5 MB PDF limit) succeeds with authenticated Cloudinary type
        pdf_bytes = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n' + (b'A' * (2 * 1024 * 1024))
        valid_pdf = SimpleUploadedFile('noc_letter.pdf', pdf_bytes, content_type='application/pdf')
        with patch('admin_api.views.upload_candidate_document_to_cloudinary') as mock_up:
            mock_up.return_value = {
                'secure_url': 'https://res.cloudinary.com/demo/raw/authenticated/v1/doc.pdf',
                'public_id': 'upay-services/production/documents/interns/202601/noc',
                'resource_type': 'raw',
                'bytes': len(pdf_bytes),
                'format': 'pdf',
            }
            doc_ok = sc.post(
                '/api/admin/candidate-documents/',
                {
                    'owner_type': 'intern',
                    'owner_id': str(intern.id),
                    'document_type': 'other',
                    'custom_label': 'College NOC',
                    'file': valid_pdf,
                },
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(doc_ok.status_code, 201)
            doc_id = doc_ok.json()['data']['id']
            self.assertEqual(doc_ok.json()['data']['display_label'], 'College NOC')
            # Cloudinary raw URL must NOT be exposed in serializer response
            self.assertNotIn('cloudinary.com', json.dumps(doc_ok.json()))
            mock_up.assert_called_once()

            # Multiple documents of the same type allowed for one candidate without overwriting
            mock_up.return_value = {
                'secure_url': 'https://res.cloudinary.com/demo/image/authenticated/v1/aadhaar_front.png',
                'public_id': 'upay-services/production/documents/interns/202601/aadhaar1',
                'resource_type': 'image',
                'bytes': 128,
                'format': 'png',
            }
            aadhaar1 = sc.post(
                '/api/admin/candidate-documents/',
                {'owner_type': 'intern', 'owner_id': str(intern.id), 'document_type': 'aadhaar', 'file': SimpleUploadedFile('front.png', self._png_bytes(128), content_type='image/png')},
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            aadhaar2 = sc.post(
                '/api/admin/candidate-documents/',
                {'owner_type': 'intern', 'owner_id': str(intern.id), 'document_type': 'aadhaar', 'file': SimpleUploadedFile('back.png', self._png_bytes(128), content_type='image/png')},
                HTTP_X_CSRFTOKEN=csrf_sa,
            )
            self.assertEqual(aadhaar1.status_code, 201)
            self.assertEqual(aadhaar2.status_code, 201)
            listed = sc.get(f'/api/admin/candidate-documents/?owner_type=intern&owner_id={intern.id}')
            self.assertEqual(listed.status_code, 200)
            self.assertEqual(len(listed.json()['results']), 3)

        # Oversized PDF (> 5 MB) rejected
        too_big_pdf = SimpleUploadedFile('huge.pdf', b'%PDF-1.4\n' + (b'B' * (5 * 1024 * 1024 + 64)), content_type='application/pdf')
        doc_huge = sc.post(
            '/api/admin/candidate-documents/',
            {'owner_type': 'employee', 'owner_id': str(emp.id), 'document_type': 'pan', 'file': too_big_pdf},
            HTTP_X_CSRFTOKEN=csrf_sa,
        )
        self.assertEqual(doc_huge.status_code, 400)

        # Private document download: unauthenticated -> 401, regular admin -> 403, super_admin -> 200 streamed
        self.assertEqual(self.client.get(f'/api/admin/candidate-documents/{doc_id}/download/').status_code, 401)
        self.assertEqual(ac.get(f'/api/admin/candidate-documents/{doc_id}/download/').status_code, 403)
        self.assertEqual(
            ac.post(
                '/api/admin/candidate-documents/',
                {'owner_type': 'intern', 'owner_id': str(intern.id), 'document_type': 'pan'},
                HTTP_X_CSRFTOKEN=csrf_ad,
            ).status_code,
            403,
        )

        with patch('admin_api.views.sign_candidate_document_download_url', return_value='https://res.cloudinary.com/demo/signed-auth'), \
             patch('admin_api.views.requests.get') as mock_http_get:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.content = b'%PDF-1.4 streamed'
            mock_http_get.return_value = mock_resp

            dl_res = sc.get(f'/api/admin/candidate-documents/{doc_id}/download/?download=1')
            self.assertEqual(dl_res.status_code, 200)
            self.assertEqual(dl_res['Content-Type'], 'application/pdf')
            self.assertIn('no-store', dl_res['Cache-Control'])
            self.assertEqual(dl_res['X-Content-Type-Options'], 'nosniff')
            self.assertIn('attachment;', dl_res['Content-Disposition'])

    def test_certificate_issuance_eligibility_snapshot_number_format_and_revoke(self):
        sc = self.client_class()
        self._login_user_via_trusted_flow(sc, self.super_admin)
        csrf = self._csrf(sc)

        today = timezone.localdate()
        yy = today.year % 100

        # Manual POST to /api/admin/certificates/ is blocked cleanly (400)
        manual = sc.post(
            '/api/admin/certificates/',
            data=json.dumps({'certificate_number': 'FAKE-1', 'recipient_name': 'Fake'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(manual.status_code, 400)
        self.assertIn('/api/admin/certificates/issue/', manual.json()['message'])

        # Even if status='completed', missing end_date blocks internship certificate issuance
        intern_no_end = Intern.objects.create(
            full_name='No End Date Intern',
            internship_role='Backend Intern',
            start_date=today - timedelta(days=30),
            end_date=None,
            status='completed',
        )
        res_blank = sc.post(
            '/api/admin/certificates/issue/',
            data=json.dumps({'source_type': 'intern', 'source_id': intern_no_end.id}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(res_blank.status_code, 400)
        self.assertIn('completion/end date', res_blank.json()['message'].lower())

        # Future end_date blocks internship certificate issuance
        intern_future = Intern.objects.create(
            full_name='Future End Intern',
            internship_role='Backend Intern',
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=10),
            status='completed',
        )
        res_future = sc.post(
            '/api/admin/certificates/issue/',
            data=json.dumps({'source_type': 'intern', 'source_id': intern_future.id}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(res_future.status_code, 400)
        self.assertIn('future', res_future.json()['message'].lower())

        # Eligible intern (end_date <= today), even if client tries to pass recipient_name/issue_date override
        intern_ok = Intern.objects.create(
            full_name='Eligible Intern',
            internship_role='Data Analyst Intern',
            college_course='B.Tech CSE',
            mentor_name='Anil Sir',
            start_date=today - timedelta(days=45),
            end_date=today,
            status='active',
        )
        res_ok = sc.post(
            '/api/admin/certificates/issue/',
            data=json.dumps({
                'source_type': 'intern',
                'source_id': intern_ok.id,
                'recipient_name': 'OVERRIDDEN NAME',
                'issue_date': '2020-01-01',
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(res_ok.status_code, 201)
        cert_data = res_ok.json()['data']
        self.assertEqual(cert_data['certificate_number'], f'UPAY-INT-{yy:02d}001')
        self.assertEqual(cert_data['recipient_name'], 'Eligible Intern')
        self.assertEqual(cert_data['issue_date'], str(today))
        self.assertEqual(cert_data['mentor_name'], 'Anil Sir')

        # Growth past 999 -> UPAY-INT-YY1000
        AnnualSequenceCounter.objects.filter(scope='cert_intern', year=today.year).update(last_serial=999)
        s1000 = AnnualSequenceCounter.next_serial(scope='cert_intern', year=today.year)
        self.assertEqual(f'UPAY-INT-{yy:02d}{s1000:03d}', f'UPAY-INT-{yy:02d}1000')

        # Snapshot remains intact even after editing and deleting intern
        intern_ok.full_name = 'Changed Later'
        intern_ok.save()
        intern_ok.delete()
        cert_obj = CertificateRecord.objects.get(pk=cert_data['id'])
        self.assertIsNone(cert_obj.source_intern)
        self.assertEqual(cert_obj.recipient_name, 'Eligible Intern')
        self.assertEqual(cert_obj.mentor_name, 'Anil Sir')

        # Revoke blocks public verification & preview immediately
        rev = sc.post(
            f'/api/admin/certificates/{cert_obj.id}/revoke/',
            data=json.dumps({'reason': 'Test revocation'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.json()['data']['status'], 'revoked')
        verify_rev = self.client.get(f'/api/certificates/verify/?number={cert_obj.certificate_number}')
        self.assertEqual(verify_rev.status_code, 200)
        self.assertEqual(verify_rev.json()['certificate']['status'], 'revoked')
        self.assertFalse(verify_rev.json()['certificate'].get('can_preview', False))
        self.assertEqual(self.client.get(f'/api/certificates/preview/?number={cert_obj.certificate_number}').status_code, 403)

    def test_candidate_letters_html_sanitization_and_letterhead_access(self):
        sc = self.client_class()
        self._login_user_via_trusted_flow(sc, self.super_admin)
        csrf = self._csrf(sc)

        emp = Employee.objects.create(
            full_name='Letter Employee',
            designation='Senior Coordinator',
            department='Operations',
            joining_date=date(2024, 5, 1),
        )

        # Reject unsafe script/handler content
        bad = sc.post(
            '/api/admin/letters/',
            data=json.dumps({
                'source_type': 'employee',
                'source_id': emp.id,
                'letter_type': 'experience',
                'subject': 'Test',
                'body_html': '<p>Hello</p><script>alert(1)</script>',
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(bad.status_code, 400)

        # Preserves safe formatting tags
        good = sc.post(
            '/api/admin/letters/',
            data=json.dumps({
                'source_type': 'employee',
                'source_id': emp.id,
                'letter_type': 'experience',
                'subject': 'Experience Verification',
                'body_html': '<p><strong>Letter Employee</strong> served with <em>distinction</em>.</p><ul><li>Handled operations</li></ul>',
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(good.status_code, 201)
        data = good.json()['data']
        self.assertEqual(data['recipient_name'], 'Letter Employee')
        self.assertEqual(data['candidate_code_snapshot'], emp.employee_code)
        self.assertIn('<strong>Letter Employee</strong>', data['body_html'])
        self.assertIn('<ul><li>Handled operations</li></ul>', data['body_html'])

        # Letterhead SVG restricted to Super Admin and must negotiate Accept: image/svg+xml without HTTP 406
        self.assertEqual(self.client.get('/api/admin/letters/letterhead/', HTTP_ACCEPT='image/svg+xml').status_code, 401)
        ac = self.client_class()
        self._login_user_via_trusted_flow(ac, self.admin_user)
        self.assertEqual(ac.get('/api/admin/letters/letterhead/', HTTP_ACCEPT='image/svg+xml').status_code, 403)

        lh = sc.get('/api/admin/letters/letterhead/', HTTP_ACCEPT='image/svg+xml')
        self.assertEqual(lh.status_code, 200)
        self.assertIn('image/svg+xml', lh['Content-Type'])
        self.assertIn('no-store', lh['Cache-Control'])
        self.assertEqual(lh['X-Content-Type-Options'], 'nosniff')
        self.assertIn('3101', lh.content.decode('utf-8'))

        # Normal JSON endpoints stay strictly JSON-negotiated and are not altered globally
        list_json = sc.get('/api/admin/letters/', HTTP_ACCEPT='application/json')
        self.assertEqual(list_json.status_code, 200)
        self.assertEqual(sc.get('/api/admin/letters/', HTTP_ACCEPT='image/svg+xml').status_code, 406)


class UserManagementFirebaseProvisioningTests(TestCase):
    def setUp(self):
        cache.clear()
        self.super_admin = AdminUserProfile.objects.create(
            user_uid='uid-um-super-1',
            full_name='Super Admin',
            email='umsuper@upayservices.com',
            role='super_admin',
            is_active=True,
        )
        self.admin_user = AdminUserProfile.objects.create(
            user_uid='uid-um-admin-1',
            full_name='Regular Admin',
            email='umadmin@upayservices.com',
            role='admin',
            is_active=True,
        )
        self.staff_user = AdminUserProfile.objects.create(
            user_uid='uid-um-staff-1',
            full_name='Staff User',
            email='umstaff@upayservices.com',
            role='staff',
            module_permissions={'dashboard': ['view']},
            is_active=True,
        )

    def _login(self, client, profile):
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': profile.user_uid,
                'email': profile.email,
                'email_verified': True,
                'name': profile.full_name,
            }
            res1 = client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res1.status_code, 200)
            token = _extract_token_from_resend_call(mock_mail)
            res2 = client.post(
                '/api/admin/auth/verify-link/',
                data=json.dumps({'token': token}),
                content_type='application/json',
            )
            self.assertEqual(res2.status_code, 200)

    def _csrf(self, client):
        return client.get('/api/admin/auth/csrf/').json()['csrfToken']

    def test_super_admin_creates_firebase_and_db_user_without_storing_password(self):
        sc = self.client_class()
        self._login(sc, self.super_admin)
        csrf = self._csrf(sc)

        secret_pwd = 'UpayInitial#2026'
        mock_fb_record = MagicMock()
        mock_fb_record.uid = 'fb-created-uid-101'
        mock_fb_record.email = 'newstaff@upayservices.com'
        mock_fb_record.email_verified = False
        mock_fb_record.disabled = False
        mock_fb_record.display_name = 'New Staff Member'

        with patch('admin_api.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.create_user.return_value = mock_fb_record
            res = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'New Staff Member',
                    'email': 'NewStaff@upayservices.com',
                    'password': secret_pwd,
                    'confirm_password': secret_pwd,
                    'mobile_number': '+91-9000000001',
                    'role': 'staff',
                    'module_permissions': {'customers': ['view', 'add']},
                    'is_active': True,
                    'user_uid': 'ignored-client-uid',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )

        self.assertEqual(res.status_code, 201)
        mock_fb_auth.create_user.assert_called_once()
        _, call_kwargs = mock_fb_auth.create_user.call_args
        self.assertEqual(call_kwargs['email'], 'newstaff@upayservices.com')
        self.assertEqual(call_kwargs['password'], secret_pwd)
        self.assertFalse(call_kwargs['email_verified'])
        self.assertFalse(call_kwargs['disabled'])

        data = res.json()['data']
        self.assertEqual(data['user_uid'], 'fb-created-uid-101')
        self.assertEqual(data['email'], 'newstaff@upayservices.com')
        self.assertEqual(data['module_permissions'], {'customers': ['view', 'add']})

        # Ensure password never appears in API response, DB model, or audit logs
        self.assertNotIn(secret_pwd, json.dumps(res.json()))
        self.assertNotIn('password', data)
        created_profile = AdminUserProfile.objects.get(email='newstaff@upayservices.com')
        self.assertEqual(created_profile.user_uid, 'fb-created-uid-101')
        for audit in AdminAuditLog.objects.all():
            self.assertNotIn(secret_pwd, f'{audit.action} {audit.target_ref} {audit.outcome}')

    def test_non_super_admin_cannot_create_users(self):
        ac = self.client_class()
        self._login(ac, self.admin_user)
        csrf_ad = self._csrf(ac)

        st = self.client_class()
        self._login(st, self.staff_user)
        csrf_st = self._csrf(st)

        payload = {
            'full_name': 'Blocked User',
            'email': 'blocked@upayservices.com',
            'password': 'Password123',
            'confirm_password': 'Password123',
            'role': 'staff',
        }
        with patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            r_ad = ac.post('/api/admin/users/', data=json.dumps(payload), content_type='application/json', HTTP_X_CSRFTOKEN=csrf_ad)
            r_st = st.post('/api/admin/users/', data=json.dumps(payload), content_type='application/json', HTTP_X_CSRFTOKEN=csrf_st)
            mock_fb_auth.create_user.assert_not_called()

        self.assertEqual(r_ad.status_code, 403)
        self.assertEqual(r_st.status_code, 403)
        self.assertFalse(AdminUserProfile.objects.filter(email='blocked@upayservices.com').exists())

    def test_validation_and_duplicate_firebase_or_profile_emails_do_not_alter_existing(self):
        sc = self.client_class()
        self._login(sc, self.super_admin)
        csrf = self._csrf(sc)

        # Mismatched passwords blocked before Firebase call
        with patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            mismatch = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'Mismatch',
                    'email': 'mismatch@upayservices.com',
                    'password': 'Password123',
                    'confirm_password': 'Different123',
                    'role': 'staff',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
            mock_fb_auth.create_user.assert_not_called()
        self.assertEqual(mismatch.status_code, 400)

        # Duplicate profile email blocked before Firebase call
        with patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            dup_prof = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'Dup Profile',
                    'email': self.admin_user.email,
                    'password': 'Password123',
                    'confirm_password': 'Password123',
                    'role': 'staff',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
            mock_fb_auth.create_user.assert_not_called()
        self.assertEqual(dup_prof.status_code, 400)

        # Duplicate Firebase email fails without updating password or linking existing UID
        class EmailAlreadyExistsError(Exception):
            pass

        with patch('admin_api.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.create_user.side_effect = EmailAlreadyExistsError('The email address is already in use by another account.')
            dup_fb = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'Existing FB',
                    'email': 'existingfb@upayservices.com',
                    'password': 'NewPassword123',
                    'confirm_password': 'NewPassword123',
                    'role': 'admin',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
            mock_fb_auth.update_user.assert_not_called()
            mock_fb_auth.delete_user.assert_not_called()

        self.assertEqual(dup_fb.status_code, 400)
        self.assertEqual(dup_fb.json()['code'], 'email_already_exists')
        self.assertFalse(AdminUserProfile.objects.filter(email='existingfb@upayservices.com').exists())

    def test_db_failure_rolls_back_only_created_firebase_user(self):
        sc = self.client_class()
        self._login(sc, self.super_admin)
        csrf = self._csrf(sc)

        mock_fb_record = MagicMock()
        mock_fb_record.uid = 'fb-rollback-uid-999'
        mock_fb_record.email = 'rollback@upayservices.com'
        mock_fb_record.email_verified = False
        mock_fb_record.disabled = False
        mock_fb_record.display_name = 'Rollback User'

        with patch('admin_api.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('admin_api.firebase_service.fb_auth') as mock_fb_auth, \
             patch.object(AdminUserProfile, 'save', side_effect=RuntimeError('Simulated DB outage')):
            mock_fb_auth.create_user.return_value = mock_fb_record
            res = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'Rollback User',
                    'email': 'rollback@upayservices.com',
                    'password': 'Password123',
                    'confirm_password': 'Password123',
                    'role': 'staff',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )

        self.assertEqual(res.status_code, 500)
        mock_fb_auth.delete_user.assert_called_once_with('fb-rollback-uid-999', app='mock-app')
        self.assertFalse(AdminUserProfile.objects.filter(email='rollback@upayservices.com').exists())

    def test_newly_created_user_email_verification_login_and_password_change_flow(self):
        sc = self.client_class()
        self._login(sc, self.super_admin)
        csrf = self._csrf(sc)

        mock_fb_record = MagicMock()
        mock_fb_record.uid = 'fb-newuser-login-uid'
        mock_fb_record.email = 'newadmin@upayservices.com'
        mock_fb_record.email_verified = False
        mock_fb_record.disabled = False
        mock_fb_record.display_name = 'New Admin'

        with patch('admin_api.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('admin_api.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.create_user.return_value = mock_fb_record
            created = sc.post(
                '/api/admin/users/',
                data=json.dumps({
                    'full_name': 'New Admin',
                    'email': 'newadmin@upayservices.com',
                    'password': 'InitPassword123',
                    'confirm_password': 'InitPassword123',
                    'role': 'admin',
                }),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
        self.assertEqual(created.status_code, 201)

        # 1. Before email verification, login is blocked with email_not_verified
        new_client = self.client_class()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_verify:
            mock_verify.return_value = {
                'uid': 'fb-newuser-login-uid',
                'email': 'newadmin@upayservices.com',
                'email_verified': False,
                'name': 'New Admin',
            }
            unverified = new_client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fb-tok-unverified'}),
                content_type='application/json',
            )
        self.assertEqual(unverified.status_code, 403)
        self.assertEqual(unverified.json()['code'], 'email_not_verified')

        # 2. After verifying Firebase email, existing login + device trust flow works cleanly
        new_profile = AdminUserProfile.objects.get(user_uid='fb-newuser-login-uid')
        self._login(new_client, new_profile)
        me_res = new_client.get('/api/admin/auth/me/')
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()['user']['email'], 'newadmin@upayservices.com')

        # 3. Profile password-change acknowledgement works for this signed-in user
        csrf_new = self._csrf(new_client)
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_verify:
            mock_verify.return_value = {
                'uid': 'fb-newuser-login-uid',
                'email': 'newadmin@upayservices.com',
                'email_verified': True,
                'name': 'New Admin',
            }
            ack = new_client.post(
                '/api/admin/auth/password-reset-ack/',
                data=json.dumps({'id_token': 'fb-tok-after-pwd-change'}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_new,
            )
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(TrustedDevice.objects.filter(user_uid='fb-newuser-login-uid', is_active=True).count(), 0)
        self.assertEqual(LoginSession.objects.filter(user_uid='fb-newuser-login-uid', is_active=True).count(), 0)


@override_settings(
    TOOLS_SERVICE_URL='http://127.0.0.1:8001',
    TOOLS_INTERNAL_API_SECRET='test-proxy-shared-secret',
)
class AdminToolsProxyRBACTests(TestCase):
    def setUp(self):
        self.super_admin = AdminUserProfile.objects.create(
            user_uid='tools-proxy-sa',
            full_name='Proxy Super Admin',
            email='sa.proxy@upayservices.com',
            role='super_admin',
            is_active=True,
        )
        self.admin = AdminUserProfile.objects.create(
            user_uid='tools-proxy-admin',
            full_name='Proxy Admin',
            email='admin.proxy@upayservices.com',
            role='admin',
            is_active=True,
        )
        self.staff_ungranted = AdminUserProfile.objects.create(
            user_uid='tools-proxy-staff0',
            full_name='Staff Ungranted',
            email='staff0.proxy@upayservices.com',
            role='staff',
            is_active=True,
            module_permissions={'website': ['view']},
        )
        self.staff_granted = AdminUserProfile.objects.create(
            user_uid='tools-proxy-staff1',
            full_name='Staff Granted Tools',
            email='staff1.proxy@upayservices.com',
            role='staff',
            is_active=True,
            module_permissions={'tools': ['view', 'add'], 'tools-users': ['view']},
        )

    def _login_admin(self, profile):
        client = self.client_class()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': profile.user_uid,
                'email': profile.email,
                'email_verified': True,
                'name': profile.full_name,
            }
            res1 = client.post(
                '/api/admin/auth/login/',
                data=json.dumps({'id_token': 'fake-fb-token'}),
                content_type='application/json',
            )
            self.assertEqual(res1.status_code, 200)
            token = _extract_token_from_resend_call(mock_mail)
            res2 = client.post(
                '/api/admin/auth/verify-link/',
                data=json.dumps({'token': token}),
                content_type='application/json',
            )
            self.assertEqual(res2.status_code, 200)
        return client

    def _csrf(self, client):
        return client.get('/api/admin/auth/csrf/').json()['csrfToken']

    def _fake_upstream(self, status_code=200, data=None):
        resp = type('FakeUpstream', (), {})()
        resp.status_code = status_code
        payload = data or {'ok': True, 'results': []}
        resp.json = lambda: payload
        return resp

    def test_role_permissions_and_server_side_secret_forwarding(self):
        # Unauthenticated blocked
        anon = self.client_class().get('/api/admin/tools/')
        self.assertEqual(anon.status_code, 401)

        # Ungranted Staff blocked on tools, tools-users, and tools-logs
        staff0 = self._login_admin(self.staff_ungranted)
        self.assertEqual(staff0.get('/api/admin/tools/').status_code, 403)
        self.assertEqual(staff0.get('/api/admin/tools-users/').status_code, 403)
        self.assertEqual(staff0.get('/api/admin/tools-logs/').status_code, 403)

        # Explicitly granted Staff can access granted endpoints only
        staff1 = self._login_admin(self.staff_granted)
        with patch('admin_api.tools_proxy.requests.request', return_value=self._fake_upstream(200, {'ok': True, 'results': []})) as mock_req:
            ok_tools = staff1.get('/api/admin/tools/')
            ok_tusers = staff1.get('/api/admin/tools-users/')
        self.assertEqual(ok_tools.status_code, 200)
        self.assertEqual(ok_tusers.status_code, 200)
        self.assertEqual(staff1.get('/api/admin/tools-logs/').status_code, 403)
        self.assertEqual(mock_req.call_args.kwargs['headers']['X-Tools-Service-Secret'], 'test-proxy-shared-secret')

        # Admin can manage tools and tools-users, but CANNOT permanently delete tools or view logs
        admin_client = self._login_admin(self.admin)
        csrf_a = self._csrf(admin_client)
        with patch('admin_api.tools_proxy.requests.request', return_value=self._fake_upstream(201, {'ok': True, 'data': {'slug': 'my-tool', 'name': 'My Tool'}})):
            post_tool = admin_client.post(
                '/api/admin/tools/',
                data=json.dumps({'name': 'My Tool', 'slug': 'my-tool'}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_a,
            )
            self.assertEqual(post_tool.status_code, 201)
            post_tuser = admin_client.post(
                '/api/admin/tools-users/',
                data=json.dumps({'email': 'u@upayservices.com'}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_a,
            )
            self.assertEqual(post_tuser.status_code, 201)

        self.assertEqual(admin_client.delete('/api/admin/tools/1/', HTTP_X_CSRFTOKEN=csrf_a).status_code, 403)
        self.assertEqual(admin_client.get('/api/admin/tools-logs/').status_code, 403)

        # Super Admin can view logs and delete tools
        sa_client = self._login_admin(self.super_admin)
        csrf_sa = self._csrf(sa_client)
        with patch('admin_api.tools_proxy.requests.request', return_value=self._fake_upstream(200, {'ok': True, 'results': []})):
            self.assertEqual(sa_client.get('/api/admin/tools-logs/').status_code, 200)
            self.assertEqual(sa_client.delete('/api/admin/tools/1/', HTTP_X_CSRFTOKEN=csrf_sa).status_code, 200)

    def test_proxy_handles_missing_secret_and_unreachable_upstream(self):
        sa_client = self._login_admin(self.super_admin)
        with override_settings(TOOLS_INTERNAL_API_SECRET=''):
            no_secret = sa_client.get('/api/admin/tools/')
        self.assertEqual(no_secret.status_code, 503)

        import requests as req_lib
        with patch('admin_api.tools_proxy.requests.request', side_effect=req_lib.ConnectionError('down')):
            down = sa_client.get('/api/admin/tools/')
        self.assertEqual(down.status_code, 502)

    def test_proxy_forwards_link_existing_firebase_account_payload_without_password(self):
        admin_client = self._login_admin(self.admin)
        csrf_a = self._csrf(admin_client)
        payload = {
            'provisioning_mode': 'link',
            'full_name': 'Existing Admin',
            'email': 'existing@upayservices.com',
            'is_active': True,
        }
        upstream_ok = self._fake_upstream(
            201,
            {
                'ok': True,
                'data': {
                    'id': 9,
                    'user_code': 'TU-109',
                    'user_uid': 'fb-existing-uid',
                    'full_name': 'Existing Admin',
                    'email': 'existing@upayservices.com',
                },
            },
        )
        with patch('admin_api.tools_proxy.requests.request', return_value=upstream_ok) as mock_req:
            res = admin_client.post(
                '/api/admin/tools-users/',
                data=json.dumps(payload),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_a,
            )
        self.assertEqual(res.status_code, 201)
        forwarded = mock_req.call_args.kwargs['json']
        self.assertEqual(forwarded['provisioning_mode'], 'link')
        self.assertNotIn('password', forwarded)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                target_module='Tools Users',
                target_ref='TU-109',
                action__icontains='Linked existing Firebase account',
            ).exists()
        )


class PerUserPermissionControlsTests(TestCase):
    def setUp(self):
        self.super_admin = AdminUserProfile.objects.create(
            user_uid='perm-sa-uid',
            full_name='Main Super Admin',
            email='perm.sa@upayservices.com',
            role='super_admin',
            is_active=True,
        )
        self.admin_a = AdminUserProfile.objects.create(
            user_uid='perm-admin-a-uid',
            full_name='Admin A',
            email='perm.admina@upayservices.com',
            role='admin',
            is_active=True,
        )
        self.admin_b = AdminUserProfile.objects.create(
            user_uid='perm-admin-b-uid',
            full_name='Admin B',
            email='perm.adminb@upayservices.com',
            role='admin',
            is_active=True,
        )
        self.staff = AdminUserProfile.objects.create(
            user_uid='perm-staff-uid',
            full_name='Scoped Staff',
            email='perm.staff@upayservices.com',
            role='staff',
            is_active=True,
            module_permissions={'customers': ['view']},
        )

    def _login(self, profile):
        client = self.client_class()
        with patch('admin_api.auth_views.verify_firebase_id_token') as mock_fb, \
             patch('admin_api.auth_service.send_device_verification_email') as mock_mail:
            mock_fb.return_value = {
                'uid': profile.user_uid,
                'email': profile.email,
                'email_verified': True,
                'name': profile.full_name,
            }
            r1 = client.post('/api/admin/auth/login/', data=json.dumps({'id_token': 'tok'}), content_type='application/json')
            self.assertEqual(r1.status_code, 200)
            tok = _extract_token_from_resend_call(mock_mail)
            r2 = client.post('/api/admin/auth/verify-link/', data=json.dumps({'token': tok}), content_type='application/json')
            self.assertEqual(r2.status_code, 200)
        return client

    def _csrf(self, client):
        return client.get('/api/admin/auth/csrf/').json()['csrfToken']

    def test_super_admin_per_user_admin_grant_restriction_audit_and_self_escalation_block(self):
        sa = self._login(self.super_admin)
        csrf_sa = self._csrf(sa)

        # Grant Admin A Intern Management + revoke Offers & Customer Export; leave Admin B at role defaults
        patch_res = sa.patch(
            f'/api/admin/users/{self.admin_a.id}/',
            data=json.dumps({
                'role': 'admin',
                'module_permissions': {
                    'interns': ['view', 'add', 'edit'],
                    'offers': [],
                    'customers': ['view'],
                },
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_sa,
        )
        self.assertEqual(patch_res.status_code, 200)
        self.admin_a.refresh_from_db()
        self.assertEqual(self.admin_a.module_permissions['interns'], ['view', 'add', 'edit'])
        self.assertEqual(self.admin_a.module_permissions['offers'], [])
        self.assertIn('interns', patch_res.json()['data']['effective_permissions'])

        # Audit log records acting Super Admin, target user code, and changed permission summary
        audit = AdminAuditLog.objects.filter(
            target_module='User & Access Roles',
            target_ref=self.admin_a.user_code,
            action__icontains='Permissions updated for',
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.actor_uid, self.super_admin.user_uid)
        self.assertIn('interns:+[add,edit,view]', audit.action)
        self.assertIn('offers:-[add,edit,manage,view]', audit.action)

        # Admin A can now view/create Interns, while Admin B still gets 403 on Interns
        ca = self._login(self.admin_a)
        csrf_a = self._csrf(ca)
        cb = self._login(self.admin_b)

        self.assertEqual(ca.get('/api/admin/interns/').status_code, 200)
        self.assertEqual(cb.get('/api/admin/interns/').status_code, 403)

        # Admin A remains denied on Employees, Offers, and Customer CSV Export, while Admin B retains Offers & Export
        self.assertEqual(ca.get('/api/admin/employees/').status_code, 403)
        self.assertEqual(ca.get('/api/admin/offers/').status_code, 403)
        self.assertEqual(ca.get('/api/admin/inquiries/export/').status_code, 403)
        self.assertEqual(cb.get('/api/admin/offers/').status_code, 200)
        self.assertEqual(cb.get('/api/admin/inquiries/export/').status_code, 200)

        # Non-Super Admin cannot change own or others' permissions
        self.assertEqual(
            ca.patch(
                f'/api/admin/users/{self.admin_a.id}/',
                data=json.dumps({'module_permissions': {'employees': ['view', 'add']}}),
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf_a,
            ).status_code,
            403,
        )
        # /auth/me/ ignores any injected role/module_permissions
        ca.patch(
            '/api/admin/auth/me/',
            data=json.dumps({'full_name': 'Admin A Edited', 'role': 'super_admin', 'module_permissions': {'employees': ['view']}}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_a,
        )
        self.admin_a.refresh_from_db()
        self.assertEqual(self.admin_a.role, 'admin')
        self.assertNotIn('employees', self.admin_a.module_permissions)

    def test_staff_export_and_module_granularity(self):
        cs = self._login(self.staff)
        # Staff has customers=['view'] only -> list allowed, export 403
        self.assertEqual(cs.get('/api/admin/inquiries/').status_code, 200)
        self.assertEqual(cs.get('/api/admin/inquiries/export/').status_code, 403)

        sa = self._login(self.super_admin)
        csrf_sa = self._csrf(sa)
        sa.patch(
            f'/api/admin/users/{self.staff.id}/',
            data=json.dumps({'role': 'staff', 'module_permissions': {'customers': ['view', 'export']}}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_sa,
        )
        self.assertEqual(cs.get('/api/admin/inquiries/export/').status_code, 200)
