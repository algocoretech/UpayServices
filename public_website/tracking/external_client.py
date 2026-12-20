import json
import logging
import urllib.error
import urllib.request
from django.conf import settings
from django.db import connections

from .service_catalog import resolve_tracking_service_names

logger = logging.getLogger(__name__)


class TrackingExternalError(Exception):
    """Base error for external tracking REST API failures (fail closed)."""


class TrackingExternalNotConfiguredError(TrackingExternalError):
    """Raised when TRACKING_API_BASE_URL is not configured."""


class TrackingExternalUnavailableError(TrackingExternalError):
    """Raised on network error, timeout, 5xx, or malformed response from external tracking API."""


class ExternalTrackingClient:
    """
    REST API client for the external Application Tracking server.

    Expected external endpoint contract (configurable via settings/env):
      POST <TRACKING_API_BASE_URL><TRACKING_API_VERIFY_PATH>
      Headers:
        Content-Type: application/json
        Authorization: <TRACKING_API_AUTH_SCHEME> <TRACKING_API_KEY> (when TRACKING_API_KEY is set)
      Request JSON:
        {"application_number": "...", "mobile_number": "..."}
      Response JSON (HTTP 200 when matched):
        {
          "matched": true,
          "application": {
            "application_number": "...",
            "status": "...",
            "status_label": "...",
            "status_message": "...",
            "service_name": "...",
            "service_description": "...",
            "department_office": "...",
            "amount": "...",
            "mode_of_payment": "...",
            "payment_reference_masked": "...",
            "entry_date": "YYYY-MM-DD",
            "expected_completion_date": "YYYY-MM-DD",
            "last_updated_at": "..."
          }
        }
      Response JSON (HTTP 404 or {"matched": false} when no record matches).
    """

    def __init__(self):
        self.base_url = (getattr(settings, 'TRACKING_API_BASE_URL', '') or '').rstrip('/')
        self.verify_path = getattr(settings, 'TRACKING_API_VERIFY_PATH', '/api/v1/applications/verify/')
        self.api_key = getattr(settings, 'TRACKING_API_KEY', '') or ''
        self.auth_scheme = getattr(settings, 'TRACKING_API_AUTH_SCHEME', 'Bearer') or 'Bearer'
        self.timeout = int(getattr(settings, 'TRACKING_API_TIMEOUT_SECONDS', 8))

    def _verify_via_readonly_db(self, application_number: str, mobile_number: str):
        try:
            conn = connections['tracking']
            with conn.cursor() as cursor:
                cursor.execute(
                    'SELECT `application_number`, `status`, `remarks`, `payment_mode`, '
                    '`created_on`, `updated_on`, `expiration_time`, `client_mobile`, '
                    '`service_id`, `sub_service_id` '
                    'FROM applications WHERE UPPER(`application_number`) = %s LIMIT 5',
                    [application_number.upper()],
                )
                rows = cursor.fetchall()
        except Exception as exc:
            logger.warning('External tracking DB lookup failed: %s', exc.__class__.__name__)
            raise TrackingExternalUnavailableError('Unable to reach external tracking database.') from exc

        for row in rows:
            db_digits = ''.join(ch for ch in str(row[7] or '') if ch.isdigit())
            if len(db_digits) == 12 and db_digits.startswith('91'):
                db_digits = db_digits[2:]
            if db_digits == mobile_number:
                resolved = resolve_tracking_service_names(row[8], row[9])
                return {
                    'matched': True,
                    'application': {
                        'application_number': str(row[0] or application_number),
                        'status': str(row[1] or 'In Progress'),
                        'status_label': str(row[1] or 'In Progress'),
                        'status_message': str(row[2] or 'Application record retrieved.'),
                        'service_id': resolved['service_id'],
                        'sub_service_id': resolved['sub_service_id'],
                        'service_name': resolved['service_name'],
                        'sub_service_name': resolved['sub_service_name'],
                        'service_description': str(row[2] or ''),
                        'mode_of_payment': str(row[3] or ''),
                        'entry_date': row[4].isoformat() if hasattr(row[4], 'isoformat') else str(row[4] or ''),
                        'last_updated_at': row[5].isoformat() if hasattr(row[5], 'isoformat') else str(row[5] or ''),
                        'expected_completion_date': row[6].isoformat() if hasattr(row[6], 'isoformat') else str(row[6] or ''),
                    },
                }
        return {'matched': False, 'application': None}

    def verify_application(self, application_number: str, mobile_number: str):
        if not self.base_url:
            if 'tracking' in connections:
                return self._verify_via_readonly_db(application_number, mobile_number)
            raise TrackingExternalNotConfiguredError(
                'External tracking REST API URL is not configured.'
            )

        url = f'{self.base_url}{self.verify_path}'
        payload = json.dumps({
            'application_number': application_number,
            'mobile_number': mobile_number,
        }).encode('utf-8')

        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }
        if self.api_key:
            headers['Authorization'] = f'{self.auth_scheme} {self.api_key}'.strip()

        req = urllib.request.Request(url, data=payload, headers=headers, method='POST')

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_body = resp.read().decode('utf-8')
                data = json.loads(raw_body)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {'matched': False, 'application': None}
            logger.warning('External tracking API returned HTTP %s', exc.code)
            raise TrackingExternalUnavailableError('External tracking service returned an error.') from exc
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            logger.warning('External tracking API call failed: %s', exc.__class__.__name__)
            raise TrackingExternalUnavailableError('Unable to reach external tracking service.') from exc

        if not isinstance(data, dict) or 'matched' not in data:
            raise TrackingExternalUnavailableError('Malformed response from external tracking service.')

        if not data.get('matched'):
            return {'matched': False, 'application': None}

        app_data = data.get('application')
        if not isinstance(app_data, dict):
            raise TrackingExternalUnavailableError('Missing application payload from external tracking service.')

        return {'matched': True, 'application': app_data}
