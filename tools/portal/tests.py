import io
import json
import shutil
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .auth_service import _hash_identifier
from .models import PortalTool, ToolsAuditLog, ToolsLoginAttemptState, ToolsUserProfile


def _mock_rest_response(status_code=200, payload=None):
    resp = MagicMock()
    resp.status_code = status_code
    raw = payload or {}
    resp.content = json.dumps(raw).encode('utf-8')
    resp.json.return_value = raw
    return resp


@override_settings(
    TOOLS_INTERNAL_API_SECRET='test-internal-tools-secret-value',
    FIREBASE_WEB_API_KEY='public-web-key-for-tests',
    TOOLS_PUBLIC_URL='https://tools.upayservices.com',
)
class StandaloneToolsPortalTests(TestCase):
    def setUp(self):
        self.temp_storage = tempfile.mkdtemp(prefix='upay_tools_test_storage_')
        self.storage_override = override_settings(TOOLS_STORAGE_ROOT=self.temp_storage)
        self.storage_override.enable()
        self.addCleanup(self._cleanup_storage)

        self.active_user = ToolsUserProfile.objects.create(
            user_uid='uid-tools-active',
            full_name='Tools Operator',
            email='operator@upayservices.com',
            is_active=True,
        )
        self.disabled_user = ToolsUserProfile.objects.create(
            user_uid='uid-tools-disabled',
            full_name='Disabled Operator',
            email='disabled@upayservices.com',
            is_active=False,
        )
        self.client = Client()

    def _cleanup_storage(self):
        self.storage_override.disable()
        shutil.rmtree(self.temp_storage, ignore_errors=True)

    def _login_user(self, email='operator@upayservices.com', uid='uid-tools-active', verified=True):
        with patch('portal.auth_service.http_requests.post', return_value=_mock_rest_response(200, {'idToken': 'fb-tok-1'})), \
             patch('portal.auth_service.verify_firebase_id_token', return_value={'uid': uid, 'email': email, 'email_verified': verified}):
            return self.client.post(
                '/auth/login',
                data=json.dumps({'email': email, 'password': 'ValidPassword123'}),
                content_type='application/json',
            )

    def test_legacy_tools_import_preserves_all_eight_utilities_and_sandbox_isolation(self):
        call_command('import_legacy_tools')
        self.assertEqual(PortalTool.objects.count(), 8)

        # Unauthenticated redirects to login
        anon_dash = self.client.get('/dashboard/')
        self.assertEqual(anon_dash.status_code, 302)
        anon_legacy = self.client.get('/service-one.html')
        self.assertEqual(anon_legacy.status_code, 302)

        # Authenticate in one step (no OTP / device trust)
        login_res = self._login_user()
        self.assertEqual(login_res.status_code, 200)
        self.assertTrue(login_res.json()['ok'])
        self.assertEqual(login_res.json()['redirect_url'], '/dashboard/')

        dash_res = self.client.get('/dashboard/')
        self.assertEqual(dash_res.status_code, 200)
        self.assertContains(dash_res, 'new-rent-agreement')

        # Legacy route redirects to /t/new-rent-agreement/
        legacy_res = self.client.get('/service-one.html')
        self.assertEqual(legacy_res.status_code, 302)
        self.assertEqual(legacy_res['Location'], '/t/new-rent-agreement/')

        # Tool viewer embeds sandboxed iframe without allow-same-origin
        detail_res = self.client.get('/t/new-rent-agreement/')
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'sandbox="allow-scripts allow-forms allow-downloads allow-modals allow-popups"')
        self.assertNotContains(detail_res, 'allow-same-origin')
        self.assertEqual(detail_res['X-Robots-Tag'], 'noindex, nofollow')

        # Load the actual migrated HTML inside the signed sandbox route and check original markup/functionality
        import re
        html_body = detail_res.content.decode('utf-8')
        match = re.search(r'src="(/sandbox/new-rent-agreement/[^"]+)"', html_body)
        self.assertIsNotNone(match)
        sandbox_resp = self.client.get(match.group(1))
        self.assertEqual(sandbox_resp.status_code, 200)
        sandbox_content = b''.join(sandbox_resp.streaming_content).decode('utf-8')
        self.assertIn('sandbox allow-scripts allow-forms allow-downloads allow-modals allow-popups', sandbox_resp['Content-Security-Policy'])
        self.assertNotIn('allow-same-origin', sandbox_resp['Content-Security-Policy'])
        self.assertIn('<script', sandbox_content.lower())

        # Verify all 8 migrated legacy slugs load cleanly
        legacy_slugs = [
            'new-rent-agreement',
            'illiterate-affidavit',
            'lost-card-affidavit',
            'marriage-affidavit',
            'name-mismatch-family-id',
            'daily-closing-balance',
            'rto-parivahan-forms',
            'birth-certificate-affidavits',
        ]
        for i, slug in enumerate(legacy_slugs, start=1):
            r = self.client.get(f'/t/{slug}/')
            self.assertEqual(r.status_code, 200, f'Failed loading migrated tool {slug} (#{i})')

    def test_firebase_profile_gates_and_email_verification_resend(self):
        # Active Firebase user WITHOUT ToolsUserProfile is denied
        res_no_profile = self._login_user(email='stranger@upayservices.com', uid='uid-stranger', verified=True)
        self.assertEqual(res_no_profile.status_code, 403)

        # Disabled ToolsUserProfile is denied
        res_disabled = self._login_user(email='disabled@upayservices.com', uid='uid-tools-disabled', verified=True)
        self.assertEqual(res_disabled.status_code, 403)

        # Unverified Firebase email returns email_not_verified + resend flow works
        res_unverified = self._login_user(email='operator@upayservices.com', uid='uid-tools-active', verified=False)
        self.assertEqual(res_unverified.status_code, 403)
        self.assertEqual(res_unverified.json()['code'], 'email_not_verified')

        with patch('portal.auth_service.http_requests.post', side_effect=[
            _mock_rest_response(200, {'idToken': 'fb-tok-unv'}),
            _mock_rest_response(200, {'email': 'operator@upayservices.com'}),
        ]), patch(
            'portal.auth_service.verify_firebase_id_token',
            return_value={'uid': 'uid-tools-active', 'email': 'operator@upayservices.com', 'email_verified': False},
        ):
            resend = self.client.post(
                '/auth/resend-verification',
                data=json.dumps({'email': 'operator@upayservices.com', 'password': 'ValidPassword123'}),
                content_type='application/json',
            )
        self.assertEqual(resend.status_code, 200)
        self.assertTrue(resend.json()['ok'])

    def test_escalating_lockout_and_reset_blocks_even_valid_credentials(self):
        bad_resp = _mock_rest_response(400, {'error': {'message': 'INVALID_LOGIN_CREDENTIALS'}})

        # 4 bad attempts -> 401
        for _ in range(4):
            with patch('portal.auth_service.http_requests.post', return_value=bad_resp):
                r = self.client.post(
                    '/auth/login',
                    data=json.dumps({'email': 'operator@upayservices.com', 'password': 'WrongPassword'}),
                    content_type='application/json',
                )
            self.assertEqual(r.status_code, 401)
            self.assertEqual(r.json()['code'], 'invalid_credentials')

        # 5th consecutive wrong attempt triggers 30-minute tier-1 lock (429)
        with patch('portal.auth_service.http_requests.post', return_value=bad_resp):
            r5 = self.client.post(
                '/auth/login',
                data=json.dumps({'email': 'operator@upayservices.com', 'password': 'WrongPassword'}),
                content_type='application/json',
            )
        self.assertEqual(r5.status_code, 429)
        self.assertEqual(r5.json()['code'], 'account_locked')
        self.assertEqual(r5.json()['lockout_tier'], 1)

        # Even VALID credentials cannot bypass the active lock (Firebase isn't even called)
        with patch('portal.auth_service.http_requests.post') as mock_post:
            blocked_valid = self.client.post(
                '/auth/login',
                data=json.dumps({'email': 'operator@upayservices.com', 'password': 'ValidPassword123'}),
                content_type='application/json',
            )
        mock_post.assert_not_called()
        self.assertEqual(blocked_valid.status_code, 429)
        self.assertEqual(blocked_valid.json()['code'], 'account_locked')

        # Expire tier-1 lock and trigger next 5 bad attempts -> 24-hour tier-2 lock
        email_hash = _hash_identifier('email', 'operator@upayservices.com')
        state = ToolsLoginAttemptState.objects.get(identifier_type='email', identifier_hash=email_hash)
        state.locked_until = timezone.now() - timedelta(seconds=10)
        state.save(update_fields=['locked_until'])

        for idx in range(5):
            with patch('portal.auth_service.http_requests.post', return_value=bad_resp):
                r_tier2 = self.client.post(
                    '/auth/login',
                    data=json.dumps({'email': 'operator@upayservices.com', 'password': 'WrongPassword'}),
                    content_type='application/json',
                )
        self.assertEqual(r_tier2.status_code, 429)
        self.assertEqual(r_tier2.json()['lockout_tier'], 2)

        state.refresh_from_db()
        delta_hours = (state.locked_until - timezone.now()).total_seconds() / 3600.0
        self.assertGreater(delta_hours, 23.5)

        # Expire tier-2 lock and perform 5 more failures -> still 24-hour lock
        state.locked_until = timezone.now() - timedelta(seconds=10)
        state.save(update_fields=['locked_until'])
        for _ in range(5):
            with patch('portal.auth_service.http_requests.post', return_value=bad_resp):
                r_tier3 = self.client.post(
                    '/auth/login',
                    data=json.dumps({'email': 'operator@upayservices.com', 'password': 'WrongPassword'}),
                    content_type='application/json',
                )
        self.assertEqual(r_tier3.status_code, 429)
        self.assertEqual(r_tier3.json()['lockout_tier'], 2)

        # Expire lock, then successful login resets failure count and tier
        state.locked_until = timezone.now() - timedelta(seconds=10)
        state.save(update_fields=['locked_until'])
        ok = self._login_user()
        self.assertEqual(ok.status_code, 200)
        self.assertFalse(ToolsLoginAttemptState.objects.filter(identifier_type='email', identifier_hash=email_hash).exists())

    def test_password_change_reauthenticates_and_clears_session_without_logging_secrets(self):
        self._login_user()
        with patch('portal.auth_service._firebase_rest_sign_in', return_value='reauth-tok') as mock_reauth, \
             patch('portal.auth_service.verify_firebase_id_token', return_value={'uid': 'uid-tools-active', 'email': 'operator@upayservices.com', 'email_verified': True}), \
             patch('portal.auth_service.update_firebase_user_password') as mock_update_pwd:
            res = self.client.post(
                '/auth/change-password',
                data=json.dumps({
                    'current_password': 'OldPassword123',
                    'new_password': 'NewStrongPassword456',
                    'confirm_password': 'NewStrongPassword456',
                }),
                content_type='application/json',
            )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()['ok'])
        mock_reauth.assert_called_once_with('operator@upayservices.com', 'OldPassword123')
        mock_update_pwd.assert_called_once_with('uid-tools-active', 'NewStrongPassword456')

        # Session must be invalidated after password update
        self.assertEqual(self.client.get('/dashboard/').status_code, 302)
        logs_text = ' '.join(ToolsAuditLog.objects.values_list('detail', flat=True))
        self.assertNotIn('OldPassword123', logs_text)
        self.assertNotIn('NewStrongPassword456', logs_text)

    def test_internal_api_secret_user_provisioning_and_zip_upload_safety(self):
        # Missing or wrong secret rejected
        unauth = self.client.get('/internal/api/users/')
        self.assertEqual(unauth.status_code, 403)
        wrong = self.client.get('/internal/api/users/', HTTP_X_TOOLS_SERVICE_SECRET='wrong-secret')
        self.assertEqual(wrong.status_code, 403)

        # Valid secret provisions Firebase user + links UID cleanly without storing password
        with patch('portal.internal_api.create_firebase_user', return_value={'uid': 'fb-new-tool-uid', 'email': 'worker@upayservices.com'}) as mock_fb:
            created = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'full_name': 'Field Worker',
                    'email': 'worker@upayservices.com',
                    'password': 'WorkerPass123',
                    'confirm_password': 'WorkerPass123',
                    'is_active': True,
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
                HTTP_X_ADMIN_ACTOR_UID='super-admin-uid',
            )
        self.assertEqual(created.status_code, 201)
        mock_fb.assert_called_once()
        data = created.json()['data']
        self.assertEqual(data['user_uid'], 'fb-new-tool-uid')
        self.assertNotIn('WorkerPass123', json.dumps(created.json()))

        # Partial DB failure deletes ONLY the newly created Firebase account
        with patch('portal.internal_api.create_firebase_user', return_value={'uid': 'fb-rollback-uid', 'email': 'rollback@upayservices.com'}), \
             patch('portal.internal_api.delete_firebase_user') as mock_del, \
             patch.object(ToolsUserProfile.objects, 'create', side_effect=RuntimeError('DB failure')):
            failed = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'full_name': 'Rollback User',
                    'email': 'rollback@upayservices.com',
                    'password': 'WorkerPass123',
                    'confirm_password': 'WorkerPass123',
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
            )
        self.assertEqual(failed.status_code, 500)
        mock_del.assert_called_once_with('fb-rollback-uid')

        # Reject malicious ZIP containing path traversal / server-executable file
        bad_zip_buf = io.BytesIO()
        with zipfile.ZipFile(bad_zip_buf, 'w') as zf:
            zf.writestr('index.html', '<html><body>hi</body></html>')
            zf.writestr('../evil.py', 'print("pwned")')
        bad_upload = SimpleUploadedFile('evil.zip', bad_zip_buf.getvalue(), content_type='application/zip')
        bad_pub = self.client.post(
            '/internal/api/tools/',
            data={'name': 'Evil Tool', 'slug': 'evil-tool', 'package': bad_upload},
            HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
        )
        self.assertEqual(bad_pub.status_code, 400)
        self.assertFalse(PortalTool.objects.filter(slug='evil-tool').exists())

        # Valid ZIP with relative CSS asset publishes atomically and serves relative asset inside sandbox
        good_zip_buf = io.BytesIO()
        with zipfile.ZipFile(good_zip_buf, 'w') as zf:
            zf.writestr('calc/index.html', '<!DOCTYPE html><html><head><link rel="stylesheet" href="assets/style.css"></head><body>OK</body></html>')
            zf.writestr('calc/assets/style.css', 'body { color: #014b96; }')
        good_upload = SimpleUploadedFile('calc.zip', good_zip_buf.getvalue(), content_type='application/zip')
        pub = self.client.post(
            '/internal/api/tools/',
            data={'name': 'GST Split Calc', 'slug': 'gst-split', 'description': 'Test ZIP package', 'package': good_upload},
            HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
        )
        self.assertEqual(pub.status_code, 201)
        self.assertEqual(pub.json()['data']['file_count'], 2)

        self._login_user()
        viewer = self.client.get('/t/gst-split/')
        self.assertEqual(viewer.status_code, 200)
        import re
        match = re.search(r'src="(/sandbox/gst-split/([^/]+)/index\.html)"', viewer.content.decode('utf-8'))
        self.assertIsNotNone(match)
        token = match.group(2)
        css_res = self.client.get(f'/sandbox/gst-split/{token}/assets/style.css')
        self.assertEqual(css_res.status_code, 200)
        self.assertIn('text/css', css_res['Content-Type'])
        self.assertIn('#014b96', b''.join(css_res.streaming_content).decode('utf-8'))

        # Traversal attempt on sandbox route returns 404
        trav_res = self.client.get(f'/sandbox/gst-split/{token}/../../manage.py')
        self.assertEqual(trav_res.status_code, 404)

    def test_link_existing_firebase_account_and_guards_without_modifying_firebase(self):
        class FakeUserNotFoundError(Exception):
            pass

        FakeUserNotFoundError.__name__ = 'UserNotFoundError'

        existing_record = MagicMock()
        existing_record.uid = 'fb-existing-admin-uid-77'
        existing_record.email = 'Existing.Admin@upayservices.com'
        existing_record.email_verified = True
        existing_record.disabled = False
        existing_record.display_name = 'Existing Admin'

        with patch('portal.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('portal.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.get_user_by_email.return_value = existing_record
            link_res = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'provisioning_mode': 'link',
                    'full_name': 'Existing Admin',
                    'email': 'Existing.Admin@upayservices.com',
                    'is_active': True,
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
                HTTP_X_ADMIN_ACTOR_UID='uid-super-admin',
            )

        self.assertEqual(link_res.status_code, 201)
        data = link_res.json()['data']
        self.assertEqual(data['user_uid'], 'fb-existing-admin-uid-77')
        self.assertEqual(data['email'], 'existing.admin@upayservices.com')
        mock_fb_auth.get_user_by_email.assert_called_once_with('existing.admin@upayservices.com', app='mock-app')
        mock_fb_auth.create_user.assert_not_called()
        mock_fb_auth.update_user.assert_not_called()
        mock_fb_auth.delete_user.assert_not_called()
        self.assertTrue(
            ToolsAuditLog.objects.filter(
                event_type='user_created',
                target_ref=data['user_code'],
                detail__icontains='Linked existing Firebase account',
            ).exists()
        )

        # Linked profile can now authenticate cleanly through /auth/login
        login_res = self._login_user(email='existing.admin@upayservices.com', uid='fb-existing-admin-uid-77', verified=True)
        self.assertEqual(login_res.status_code, 200)
        self.assertTrue(login_res.json()['ok'])

        # Duplicate email is rejected cleanly without touching Firebase
        with patch('portal.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('portal.firebase_service.fb_auth') as mock_fb_auth:
            dup_email = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'provisioning_mode': 'link',
                    'full_name': 'Existing Admin',
                    'email': 'existing.admin@upayservices.com',
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
            )
        self.assertEqual(dup_email.status_code, 400)
        self.assertEqual(dup_email.json()['code'], 'duplicate_tools_user_email')
        mock_fb_auth.get_user_by_email.assert_not_called()
        mock_fb_auth.delete_user.assert_not_called()

        # Duplicate Firebase UID returned under an alias email is rejected without touching Firebase
        alias_same_uid = MagicMock(
            uid='fb-existing-admin-uid-77',
            email='alias.admin@upayservices.com',
            email_verified=True,
            disabled=False,
            display_name='Existing Admin',
        )
        with patch('portal.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('portal.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.get_user_by_email.return_value = alias_same_uid
            dup_uid = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'provisioning_mode': 'link',
                    'full_name': 'Alias Email Same UID',
                    'email': 'alias.admin@upayservices.com',
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
            )
        self.assertEqual(dup_uid.status_code, 400)
        self.assertEqual(dup_uid.json()['code'], 'duplicate_tools_user_uid')
        mock_fb_auth.update_user.assert_not_called()
        mock_fb_auth.delete_user.assert_not_called()

        # Missing Firebase account is rejected clearly
        with patch('portal.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('portal.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.get_user_by_email.side_effect = FakeUserNotFoundError('No user record')
            missing_res = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'provisioning_mode': 'link',
                    'full_name': 'Ghost User',
                    'email': 'missing@upayservices.com',
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
            )
        self.assertEqual(missing_res.status_code, 404)
        self.assertEqual(missing_res.json()['code'], 'user_not_found')
        self.assertFalse(ToolsUserProfile.objects.filter(email='missing@upayservices.com').exists())

        # Disabled Firebase account cannot be linked
        disabled_record = MagicMock(
            uid='fb-disabled-existing-uid',
            email='disabled.fb@upayservices.com',
            email_verified=True,
            disabled=True,
            display_name='Disabled FB',
        )
        with patch('portal.firebase_service._get_firebase_app', return_value='mock-app'), \
             patch('portal.firebase_service.fb_auth') as mock_fb_auth:
            mock_fb_auth.get_user_by_email.return_value = disabled_record
            dis_res = self.client.post(
                '/internal/api/users/',
                data=json.dumps({
                    'provisioning_mode': 'link',
                    'full_name': 'Disabled FB',
                    'email': 'disabled.fb@upayservices.com',
                }),
                content_type='application/json',
                HTTP_X_TOOLS_SERVICE_SECRET='test-internal-tools-secret-value',
            )
        self.assertEqual(dis_res.status_code, 400)
        self.assertEqual(dis_res.json()['code'], 'firebase_account_disabled')
        self.assertFalse(ToolsUserProfile.objects.filter(user_uid='fb-disabled-existing-uid').exists())

    @override_settings(FIREBASE_WEB_API_KEY='')
    def test_missing_firebase_web_api_key_returns_clear_configuration_error(self):
        client = Client()
        res = client.post(
            '/auth/login',
            data=json.dumps({'email': 'operator@upayservices.com', 'password': 'ValidPassword123'}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()['code'], 'firebase_web_config_missing')
        self.assertIn('FIREBASE_WEB_API_KEY', res.json()['message'])

    def test_official_upay_logo_and_favicons_served_on_tools_pages(self):
        login_page = self.client.get('/login/')
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, '/assets/logo_light.svg')
        self.assertContains(login_page, '/assets/logo_light_icon.svg')
        self.assertContains(login_page, '/assets/favicon/favicon-32x32.png')
        self.assertNotContains(login_page, '/loho.png')

        logo_res = self.client.get('/assets/logo_light.svg')
        self.assertEqual(logo_res.status_code, 200)
        self.assertIn('image/svg+xml', logo_res['Content-Type'])
        b''.join(logo_res.streaming_content)

        icon_res = self.client.get('/assets/logo_light_icon.svg')
        self.assertEqual(icon_res.status_code, 200)
        self.assertIn('image/svg+xml', icon_res['Content-Type'])
        b''.join(icon_res.streaming_content)

        fav_res = self.client.get('/assets/favicon/favicon-32x32.png')
        self.assertEqual(fav_res.status_code, 200)
        self.assertIn('image/png', fav_res['Content-Type'])
        b''.join(fav_res.streaming_content)

        bad_fav = self.client.get('/assets/favicon/../secret.png')
        self.assertEqual(bad_fav.status_code, 404)

        self._login_user()
        dash_page = self.client.get('/dashboard/')
        self.assertEqual(dash_page.status_code, 200)
        self.assertContains(dash_page, '/assets/logo_light.svg')
        self.assertContains(dash_page, '/assets/logo_light_icon.svg')
