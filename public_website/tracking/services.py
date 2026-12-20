import hashlib
import hmac
import re
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .external_client import (
    ExternalTrackingClient,
    TrackingExternalError,
)
from .models import TrackingAccessLog, TrackingAttemptState
from .service_catalog import resolve_tracking_service_names

APP_NUMBER_REGEX = re.compile(r'^[A-Z0-9][A-Z0-9\-/]{2,62}[A-Z0-9]$')
MOBILE_REGEX = re.compile(r'^[6-9]\d{9}$')


def normalize_app_number(value: str) -> str:
    return (value or '').strip().upper()


def normalize_mobile(value: str) -> str:
    digits = re.sub(r'\D', '', value or '')
    if len(digits) == 12 and digits.startswith('91'):
        digits = digits[2:]
    return digits


def is_valid_app_number_format(value: str) -> bool:
    return bool(APP_NUMBER_REGEX.match(normalize_app_number(value)))


def is_valid_mobile_format(value: str) -> bool:
    return bool(MOBILE_REGEX.match(normalize_mobile(value)))


def _hash_identifier(identifier_type: str, value: str) -> str:
    key = settings.SECRET_KEY.encode('utf-8')
    msg = f'{identifier_type}:{value}'.encode('utf-8')
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def mask_app_number(app_number: str) -> str:
    if len(app_number) <= 4:
        return '****'
    return f'{app_number[:4]}****{app_number[-2:]}'


def mask_mobile(mobile: str) -> str:
    if len(mobile) != 10:
        return '**********'
    return f'+91 {mobile[:2]}••••••{mobile[-2:]}'


def get_active_lockout(app_number: str = '', mobile: str = ''):
    """Return active TrackingAttemptState if either identifier is currently locked."""
    now = timezone.now()
    checks = []
    if app_number:
        checks.append(('app_number', _hash_identifier('app_number', normalize_app_number(app_number))))
    if mobile:
        checks.append(('mobile', _hash_identifier('mobile', normalize_mobile(mobile))))

    active_states = []
    for id_type, id_hash in checks:
        state = TrackingAttemptState.objects.filter(
            identifier_type=id_type,
            identifier_hash=id_hash,
            locked_until__gt=now,
        ).first()
        if state:
            active_states.append(state)

    if not active_states:
        return None
    return max(active_states, key=lambda s: s.locked_until)


def _record_failure_for_identifier(identifier_type: str, raw_value: str, now):
    max_attempts = getattr(settings, 'TRACKING_MAX_ATTEMPTS', 5)
    first_mins = getattr(settings, 'TRACKING_FIRST_LOCKOUT_MINUTES', 30)
    extended_hours = getattr(settings, 'TRACKING_EXTENDED_LOCKOUT_HOURS', 24)

    id_hash = _hash_identifier(identifier_type, raw_value)
    state, _ = TrackingAttemptState.objects.select_for_update().get_or_create(
        identifier_type=identifier_type,
        identifier_hash=id_hash,
    )

    if state.locked_until and state.locked_until > now:
        return state

    state.failed_attempts += 1
    if state.failed_attempts >= max_attempts:
        if state.lockout_tier == 0:
            state.lockout_tier = 1
            state.locked_until = now + timedelta(minutes=first_mins)
        else:
            state.lockout_tier = 2
            state.locked_until = now + timedelta(hours=extended_hours)
        state.failed_attempts = 0

    state.save()
    return state


def _reset_identifier_state(identifier_type: str, raw_value: str):
    id_hash = _hash_identifier(identifier_type, raw_value)
    TrackingAttemptState.objects.filter(
        identifier_type=identifier_type,
        identifier_hash=id_hash,
    ).delete()


def sanitize_external_application(raw_app: dict, fallback_app_number: str, mobile: str) -> dict:
    """Whitelisted customer-safe fields from external tracking REST API response."""
    allowed = {
        'application_number': str(raw_app.get('application_number') or fallback_app_number),
        'masked_mobile': mask_mobile(mobile),
        'status': str(raw_app.get('status') or ''),
        'status_label': str(raw_app.get('status_label') or ''),
        'status_message': str(raw_app.get('status_message') or ''),
        'service_id': str(raw_app.get('service_id') or ''),
        'sub_service_id': str(raw_app.get('sub_service_id') or ''),
        'service_name': str(raw_app.get('service_name') or '').strip() or 'Not available',
        'sub_service_name': str(raw_app.get('sub_service_name') or '').strip() or 'Not available',
        'service_description': str(raw_app.get('service_description') or ''),
        'entry_date': str(raw_app.get('entry_date') or ''),
        'last_updated_at': str(raw_app.get('last_updated_at') or ''),
    }
    if (
        (allowed['service_id'] and allowed['service_name'] in ('Not available', 'UPAY Application', 'UPAY Service'))
        or (allowed['sub_service_id'] and allowed['sub_service_name'] == 'Not available')
    ):
        resolved = resolve_tracking_service_names(allowed['service_id'], allowed['sub_service_id'])
        if allowed['service_id']:
            allowed['service_name'] = resolved['service_name']
        if allowed['sub_service_id']:
            allowed['sub_service_name'] = resolved['sub_service_name']

    for optional_key in (
        'department_office',
        'mode_of_payment',
        'payment_reference_masked',
        'expected_completion_date',
    ):
        val = raw_app.get(optional_key)
        if val not in (None, ''):
            allowed[optional_key] = str(val)
    return allowed


@transaction.atomic
def verify_application(app_number: str, mobile: str, flow: str = 'flow_a', client_ip=None):
    """Shared server-side verification for Flow A and Flow B via External Tracking REST API."""
    norm_app = normalize_app_number(app_number)
    norm_mob = normalize_mobile(mobile)
    now = timezone.now()

    active_lock = get_active_lockout(norm_app, norm_mob)
    if active_lock:
        TrackingAccessLog.objects.create(
            application_number_masked=mask_app_number(norm_app),
            outcome='locked',
            flow=flow,
            client_ip=client_ip,
        )
        return {
            'status': 'locked',
            'lockout_tier': active_lock.lockout_tier,
            'locked_until': active_lock.locked_until,
        }

    client = ExternalTrackingClient()
    try:
        ext_result = client.verify_application(norm_app, norm_mob)
    except TrackingExternalError as exc:
        # Fail closed without penalizing the user's attempt counter on external outage
        TrackingAccessLog.objects.create(
            application_number_masked=mask_app_number(norm_app),
            outcome='external_error',
            flow=flow,
            client_ip=client_ip,
        )
        return {
            'status': 'external_error',
            'message': str(exc),
        }

    if ext_result.get('matched'):
        _reset_identifier_state('app_number', norm_app)
        _reset_identifier_state('mobile', norm_mob)
        TrackingAccessLog.objects.create(
            application_number_masked=mask_app_number(norm_app),
            outcome='verified',
            flow=flow,
            client_ip=client_ip,
        )
        sanitized = sanitize_external_application(ext_result['application'], norm_app, norm_mob)
        return {
            'status': 'verified',
            'application': sanitized,
        }

    # No match -> increment failure counters for both identifiers
    app_state = _record_failure_for_identifier('app_number', norm_app, now)
    mob_state = _record_failure_for_identifier('mobile', norm_mob, now)

    TrackingAccessLog.objects.create(
        application_number_masked=mask_app_number(norm_app),
        outcome='no_match',
        flow=flow,
        client_ip=client_ip,
    )

    triggered_lock = None
    for st in (app_state, mob_state):
        if st.locked_until and st.locked_until > now:
            if triggered_lock is None or st.locked_until > triggered_lock.locked_until:
                triggered_lock = st

    if triggered_lock:
        return {
            'status': 'locked',
            'lockout_tier': triggered_lock.lockout_tier,
            'locked_until': triggered_lock.locked_until,
        }

    remaining = max(
        0,
        getattr(settings, 'TRACKING_MAX_ATTEMPTS', 5) - max(app_state.failed_attempts, mob_state.failed_attempts),
    )
    return {
        'status': 'no_match',
        'attempts_remaining': remaining,
    }
