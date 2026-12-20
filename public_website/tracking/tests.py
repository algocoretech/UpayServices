from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone

from .external_client import ExternalTrackingClient, TrackingExternalNotConfiguredError
from .models import TrackingAttemptState
from .service_catalog import resolve_tracking_service_names


SAMPLE_EXTERNAL_APP = {
    'application_number': 'UPAY-2026-1001',
    'status': 'Approved',
    'status_label': 'Ready for Collection',
    'service_name': 'Income Certificate',
    'service_description': 'Income Certificate application processing',
    'amount': '₹ 250.00',
    'mode_of_payment': 'UPI',
    'entry_date': '2026-12-01',
    'expected_completion_date': '2026-12-10',
    'last_updated_at': '05 Dec 2026, 12:00 PM IST',
}


class ApplicationTrackingTests(TestCase):
    @patch('tracking.services.ExternalTrackingClient.verify_application')
    def test_flow_a_homepage_to_locked_verify_to_status(self, mock_verify):
        mock_verify.return_value = {'matched': True, 'application': SAMPLE_EXTERNAL_APP}

        init_res = self.client.post(
            '/api/tracking/init/',
            data={'application_number': 'upay-2026-1001'},
            content_type='application/json',
        )
        self.assertEqual(init_res.status_code, 200)
        self.assertEqual(init_res.json()['redirect_url'], '/track/verify/')

        step2 = self.client.get('/track/verify/')
        self.assertEqual(step2.status_code, 200)
        self.assertContains(step2, 'value="UPAY-2026-1001" readonly')

        verify_res = self.client.post(
            '/api/tracking/verify/',
            data={'flow': 'flow_a', 'mobile_number': '9876543210', 'consent': True},
            content_type='application/json',
        )
        self.assertEqual(verify_res.status_code, 200)
        self.assertEqual(verify_res.json()['outcome'], 'verified')

        status_page = self.client.get('/track/status/')
        self.assertEqual(status_page.status_code, 200)
        self.assertContains(status_page, 'Income Certificate')
        self.assertContains(status_page, '+91 98••••••10')
        self.assertNotContains(status_page, '9876543210')
        self.assertNotContains(status_page, '250.00')
        self.assertNotContains(status_page, '>Amount<')

    @patch('tracking.services.ExternalTrackingClient.verify_application')
    def test_flow_b_header_track_both_fields_editable(self, mock_verify):
        mock_verify.return_value = {'matched': True, 'application': SAMPLE_EXTERNAL_APP}

        page = self.client.get('/track/')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'id="trackAppNumberInput"')
        self.assertContains(page, 'id="trackMobileInput"')
        self.assertNotContains(page, 'readonly')

        verify_res = self.client.post(
            '/api/tracking/verify/',
            data={
                'flow': 'flow_b',
                'application_number': 'UPAY-2026-1001',
                'mobile_number': '9876543210',
                'consent': True,
            },
            content_type='application/json',
        )
        self.assertEqual(verify_res.status_code, 200)
        self.assertEqual(verify_res.json()['redirect_url'], '/track/status/')

    def test_unauthenticated_status_access_is_blocked(self):
        api_res = self.client.get('/api/tracking/status/')
        self.assertEqual(api_res.status_code, 401)
        page_res = self.client.get('/track/status/')
        self.assertEqual(page_res.status_code, 302)

    @patch('tracking.services.ExternalTrackingClient.verify_application')
    def test_fail_closed_when_external_api_unconfigured(self, mock_verify):
        mock_verify.side_effect = TrackingExternalNotConfiguredError('Not configured')
        res = self.client.post(
            '/api/tracking/verify/',
            data={
                'flow': 'flow_b',
                'application_number': 'UPAY-2026-1001',
                'mobile_number': '9876543210',
                'consent': True,
            },
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()['outcome'], 'external_error')
        # Must NOT count external outage toward lockout
        self.assertEqual(TrackingAttemptState.objects.count(), 0)

    @patch('tracking.services.ExternalTrackingClient.verify_application')
    def test_lockout_30_min_then_24_hour_after_5_failures(self, mock_verify):
        mock_verify.return_value = {'matched': False, 'application': None}

        for _ in range(4):
            res = self.client.post(
                '/api/tracking/verify/',
                data={
                    'flow': 'flow_b',
                    'application_number': 'UPAY-2026-1001',
                    'mobile_number': '9999999999',
                    'consent': True,
                },
                content_type='application/json',
            )
            self.assertEqual(res.status_code, 404)
            self.assertEqual(res.json()['outcome'], 'no_match')

        res5 = self.client.post(
            '/api/tracking/verify/',
            data={
                'flow': 'flow_b',
                'application_number': 'UPAY-2026-1001',
                'mobile_number': '9999999999',
                'consent': True,
            },
            content_type='application/json',
        )
        self.assertEqual(res5.status_code, 429)
        self.assertEqual(res5.json()['outcome'], 'locked')
        self.assertEqual(res5.json()['lockout_tier'], 1)

        lock_page = self.client.get('/track/lockout/')
        self.assertEqual(lock_page.status_code, 200)
        self.assertContains(lock_page, 'Too Many Incorrect Attempts')

        TrackingAttemptState.objects.update(locked_until=timezone.now() - timedelta(minutes=1))
        for _ in range(4):
            res = self.client.post(
                '/api/tracking/verify/',
                data={
                    'flow': 'flow_b',
                    'application_number': 'UPAY-2026-1001',
                    'mobile_number': '9999999999',
                    'consent': True,
                },
                content_type='application/json',
            )
            self.assertEqual(res.status_code, 404)

        res10 = self.client.post(
            '/api/tracking/verify/',
            data={
                'flow': 'flow_b',
                'application_number': 'UPAY-2026-1001',
                'mobile_number': '9999999999',
                'consent': True,
            },
            content_type='application/json',
        )
        self.assertEqual(res10.status_code, 429)
        self.assertEqual(res10.json()['lockout_tier'], 2)

    def test_service_and_sub_service_resolution_and_amount_hidden(self):
        resolved = resolve_tracking_service_names('adhar', 'adhar.addressUpdate')
        self.assertEqual(resolved['service_name'], 'Aadhaar Services')
        self.assertEqual(resolved['sub_service_name'], 'Address Update')

        missing = resolve_tracking_service_names('', None)
        self.assertEqual(missing['service_name'], 'Not available')
        self.assertEqual(missing['sub_service_name'], 'Not available')

        class FakeCursor:
            def execute(self, sql, params=None):
                self.sql = sql

            def fetchall(self):
                return [(
                    'UPAY-2026-2002',
                    'In Progress',
                    'Under verification',
                    'UPI',
                    '2026-12-10',
                    '2026-12-12',
                    '2026-12-20',
                    '9876543210',
                    'pan',
                    'pan.new',
                )]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class FakeConn:
            def cursor(self):
                return FakeCursor()

        with patch('tracking.external_client.connections', {'tracking': FakeConn()}), \
             self.settings(TRACKING_API_BASE_URL=''):
            client = ExternalTrackingClient()
            out = client.verify_application('UPAY-2026-2002', '9876543210')

        self.assertTrue(out['matched'])
        app = out['application']
        self.assertEqual(app['service_id'], 'pan')
        self.assertEqual(app['sub_service_id'], 'pan.new')
        self.assertEqual(app['service_name'], 'PAN Card Services')
        self.assertEqual(app['sub_service_name'], 'New PAN Card')
        self.assertNotIn('amount', app)
