import hashlib
import hmac
import json
import re
from datetime import timedelta

import requests as http_requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .firebase_service import (
    FirebaseVerificationError,
    update_firebase_user_password,
    verify_firebase_id_token,
)
from .models import ToolsAuditLog, ToolsLoginAttemptState, ToolsUserProfile

TOOLS_SESSION_UID = 'tools_user_uid'
TOOLS_SESSION_EMAIL = 'tools_user_email'
TOOLS_SESSION_NAME = 'tools_user_name'
TOOLS_SESSION_LOGIN_AT = 'tools_login_at'

TOOLS_MAX_ATTEMPTS = 5
TOOLS_FIRST_LOCK_MINUTES = 30
TOOLS_EXTENDED_LOCK_HOURS = 24
TOOLS_IP_MAX_ATTEMPTS = 25
TOOLS_IP_LOCK_MINUTES = 15


class ToolsAuthError(Exception):
    def __init__(self, message, *, code='auth_error', http_status=401, retry_after=None, locked_until=None, tier=0):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.retry_after = retry_after
        self.locked_until = locked_until
        self.tier = tier


def normalize_email(raw: str) -> str:
    return (raw or '').strip().lower()


def mask_email(email: str) -> str:
    email = normalize_email(email)
    if '@' not in email:
        return '***'
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        return f'{local[0]}***@{domain}'
    return f'{local[:2]}***@{domain}'


def get_client_ip(request) -> str | None:
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _hash_identifier(identifier_type: str, raw_value: str) -> str:
    key = settings.SECRET_KEY.encode('utf-8')
    msg = f'tools:{identifier_type}:{raw_value}'.encode('utf-8')
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def get_active_lockout(*, email: str = '', ip_address: str = ''):
    now = timezone.now()
    checks = []
    norm_email = normalize_email(email)
    if norm_email:
        checks.append(('email', _hash_identifier('email', norm_email)))
    if ip_address:
        checks.append(('ip', _hash_identifier('ip', ip_address.strip())))

    active = []
    for id_type, id_hash in checks:
        state = ToolsLoginAttemptState.objects.filter(
            identifier_type=id_type,
            identifier_hash=id_hash,
            locked_until__gt=now,
        ).first()
        if state:
            active.append(state)

    if not active:
        return None
    return max(active, key=lambda s: s.locked_until)


def record_failed_login_attempt(*, email: str, ip_address: str | None) -> tuple[ToolsLoginAttemptState | None, ToolsLoginAttemptState | None]:
    now = timezone.now()
    email_state = None
    ip_state = None
    norm_email = normalize_email(email)

    with transaction.atomic():
        if norm_email:
            email_hash = _hash_identifier('email', norm_email)
            email_state, _ = ToolsLoginAttemptState.objects.select_for_update().get_or_create(
                identifier_type='email',
                identifier_hash=email_hash,
            )
            if not (email_state.locked_until and email_state.locked_until > now):
                email_state.failed_attempts += 1
                if email_state.failed_attempts >= TOOLS_MAX_ATTEMPTS:
                    if email_state.lockout_tier == 0:
                        email_state.lockout_tier = 1
                        email_state.locked_until = now + timedelta(minutes=TOOLS_FIRST_LOCK_MINUTES)
                    else:
                        email_state.lockout_tier = 2
                        email_state.locked_until = now + timedelta(hours=TOOLS_EXTENDED_LOCK_HOURS)
                    email_state.failed_attempts = 0
                email_state.save()

        if ip_address:
            ip_hash = _hash_identifier('ip', ip_address.strip())
            ip_state, _ = ToolsLoginAttemptState.objects.select_for_update().get_or_create(
                identifier_type='ip',
                identifier_hash=ip_hash,
            )
            if not (ip_state.locked_until and ip_state.locked_until > now):
                ip_state.failed_attempts += 1
                if ip_state.failed_attempts >= TOOLS_IP_MAX_ATTEMPTS:
                    ip_state.lockout_tier = 1
                    ip_state.locked_until = now + timedelta(minutes=TOOLS_IP_LOCK_MINUTES)
                    ip_state.failed_attempts = 0
                ip_state.save()

    return email_state, ip_state


def reset_failed_login_state(*, email: str, ip_address: str | None = None) -> None:
    norm_email = normalize_email(email)
    if norm_email:
        ToolsLoginAttemptState.objects.filter(
            identifier_type='email',
            identifier_hash=_hash_identifier('email', norm_email),
        ).delete()
    if ip_address:
        ToolsLoginAttemptState.objects.filter(
            identifier_type='ip',
            identifier_hash=_hash_identifier('ip', ip_address.strip()),
        ).delete()


def log_tools_event(*, event_type: str, target_ref: str = '', actor_uid: str = '', detail: str = '', ip_address: str | None = None):
    ToolsAuditLog.objects.create(
        actor_uid=(actor_uid or '')[:128],
        target_ref=(target_ref or '')[:160],
        event_type=event_type,
        detail=(detail or '')[:255],
        ip_address=ip_address,
    )


def _firebase_rest_sign_in(email: str, password: str) -> str:
    api_key = getattr(settings, 'FIREBASE_WEB_API_KEY', '') or ''
    if not api_key:
        raise ToolsAuthError(
            'FIREBASE_WEB_API_KEY is not configured on the Tools server.',
            code='firebase_web_config_missing',
            http_status=503,
        )

    url = f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}'
    try:
        resp = http_requests.post(
            url,
            json={'email': email, 'password': password, 'returnSecureToken': True},
            timeout=10,
        )
    except http_requests.RequestException as exc:
        raise ToolsAuthError(
            'Unable to reach authentication service. Please try again shortly.',
            code='firebase_unreachable',
            http_status=503,
        ) from exc

    data = resp.json() if resp.content else {}
    if resp.status_code != 200:
        err_msg = ((data.get('error') or {}).get('message') or '').upper()
        if 'USER_DISABLED' in err_msg:
            raise ToolsAuthError('This account is disabled. Contact Super Admin.', code='account_disabled', http_status=403)
        if 'TOO_MANY_ATTEMPTS_TRY_LATER' in err_msg:
            raise ToolsAuthError('Too many failed attempts. Please wait and try again later.', code='firebase_throttled', http_status=429)
        raise ToolsAuthError('Invalid email or password.', code='invalid_credentials', http_status=401)

    id_token = data.get('idToken') or ''
    if not id_token:
        raise ToolsAuthError('Authentication failed.', code='invalid_token', http_status=401)
    return id_token


def authenticate_tools_user(*, email: str, password: str, ip_address: str | None) -> tuple[ToolsUserProfile, dict]:
    norm_email = normalize_email(email)
    if not norm_email or not password:
        raise ToolsAuthError('Email and password are required.', code='missing_credentials', http_status=400)

    active_lock = get_active_lockout(email=norm_email, ip_address=ip_address or '')
    if active_lock:
        seconds_left = max(1, int((active_lock.locked_until - timezone.now()).total_seconds()))
        log_tools_event(
            event_type='login_locked',
            target_ref=mask_email(norm_email),
            detail=f'Blocked active tier-{active_lock.lockout_tier} lockout',
            ip_address=ip_address,
        )
        duration_label = '30 minutes' if active_lock.lockout_tier == 1 else '24 hours'
        raise ToolsAuthError(
            f'Too many failed login attempts. Login is temporarily locked for {duration_label}. Please try again later.',
            code='account_locked',
            http_status=429,
            retry_after=seconds_left,
            locked_until=active_lock.locked_until.isoformat(),
            tier=active_lock.lockout_tier,
        )

    try:
        id_token = _firebase_rest_sign_in(norm_email, password)
        claims = verify_firebase_id_token(id_token)
    except ToolsAuthError as exc:
        if exc.code == 'invalid_credentials':
            email_state, ip_state = record_failed_login_attempt(email=norm_email, ip_address=ip_address)
            locked = email_state if (email_state and email_state.locked_until and email_state.locked_until > timezone.now()) else None
            if not locked and ip_state and ip_state.locked_until and ip_state.locked_until > timezone.now():
                locked = ip_state
            if locked:
                log_tools_event(
                    event_type='login_locked',
                    target_ref=mask_email(norm_email),
                    detail=f'Triggered tier-{locked.lockout_tier} lockout after {TOOLS_MAX_ATTEMPTS} failures',
                    ip_address=ip_address,
                )
                duration_label = '30 minutes' if locked.lockout_tier == 1 else '24 hours'
                raise ToolsAuthError(
                    f'Too many failed login attempts. Login is locked for {duration_label}.',
                    code='account_locked',
                    http_status=429,
                    retry_after=max(1, int((locked.locked_until - timezone.now()).total_seconds())),
                    locked_until=locked.locked_until.isoformat(),
                    tier=locked.lockout_tier,
                ) from exc

            log_tools_event(
                event_type='login_failed',
                target_ref=mask_email(norm_email),
                detail=f'Invalid credentials (attempt {email_state.failed_attempts if email_state else 1}/{TOOLS_MAX_ATTEMPTS})',
                ip_address=ip_address,
            )
        raise
    except FirebaseVerificationError as exc:
        log_tools_event(
            event_type='login_failed',
            target_ref=mask_email(norm_email),
            detail=f'Token verification failed ({exc.code})',
            ip_address=ip_address,
        )
        raise ToolsAuthError('Invalid email or password.', code=exc.code, http_status=401) from exc

    if not claims['email_verified']:
        reset_failed_login_state(email=norm_email, ip_address=ip_address)
        log_tools_event(
            event_type='email_unverified',
            target_ref=mask_email(claims['email']),
            actor_uid=claims['uid'],
            detail='Blocked unverified Firebase email sign-in',
            ip_address=ip_address,
        )
        raise ToolsAuthError(
            'Please verify your email address before signing in to the Tools Portal.',
            code='email_not_verified',
            http_status=403,
        )

    profile = ToolsUserProfile.objects.filter(user_uid=claims['uid']).first()
    if not profile:
        log_tools_event(
            event_type='login_denied',
            target_ref=mask_email(claims['email']),
            actor_uid=claims['uid'],
            detail='Firebase user has no ToolsUserProfile',
            ip_address=ip_address,
        )
        raise ToolsAuthError(
            'Your account is not authorized to access UPAY Tools.',
            code='not_authorized',
            http_status=403,
        )

    if not profile.is_active:
        log_tools_event(
            event_type='login_denied',
            target_ref=mask_email(claims['email']),
            actor_uid=claims['uid'],
            detail='Tools account disabled',
            ip_address=ip_address,
        )
        raise ToolsAuthError(
            'Your Tools access is currently disabled. Contact Super Admin.',
            code='account_disabled',
            http_status=403,
        )

    reset_failed_login_state(email=norm_email, ip_address=ip_address)
    return profile, claims


def send_verification_email_for_credentials(*, email: str, password: str, ip_address: str | None) -> None:
    norm_email = normalize_email(email)
    if not norm_email or not password:
        raise ToolsAuthError('Enter your email and password first.', code='missing_credentials', http_status=400)

    active_lock = get_active_lockout(email=norm_email, ip_address=ip_address or '')
    if active_lock:
        raise ToolsAuthError(
            'Too many failed attempts. Please wait before requesting another verification email.',
            code='account_locked',
            http_status=429,
        )

    try:
        id_token = _firebase_rest_sign_in(norm_email, password)
        claims = verify_firebase_id_token(id_token)
    except ToolsAuthError as exc:
        if exc.code == 'invalid_credentials':
            record_failed_login_attempt(email=norm_email, ip_address=ip_address)
        raise
    except FirebaseVerificationError as exc:
        raise ToolsAuthError('Authentication check failed.', code=exc.code, http_status=401) from exc

    if claims['email_verified']:
        return

    api_key = getattr(settings, 'FIREBASE_WEB_API_KEY', '') or ''
    url = f'https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key={api_key}'
    try:
        resp = http_requests.post(
            url,
            json={'requestType': 'VERIFY_EMAIL', 'idToken': id_token},
            timeout=10,
        )
    except http_requests.RequestException as exc:
        raise ToolsAuthError('Unable to reach verification service.', code='firebase_unreachable', http_status=503) from exc

    if resp.status_code != 200:
        raise ToolsAuthError('Could not send verification email right now. Please try again later.', code='verification_send_failed', http_status=502)


def send_tools_password_reset_email(*, email: str) -> None:
    norm_email = normalize_email(email)
    if not norm_email:
        raise ToolsAuthError('Please enter your email address.', code='missing_email', http_status=400)

    api_key = getattr(settings, 'FIREBASE_WEB_API_KEY', '') or ''
    if not api_key:
        raise ToolsAuthError('Authentication configuration is missing.', code='firebase_web_config_missing', http_status=503)

    url = f'https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key={api_key}'
    try:
        http_requests.post(
            url,
            json={'requestType': 'PASSWORD_RESET', 'email': norm_email},
            timeout=10,
        )
    except http_requests.RequestException as exc:
        raise ToolsAuthError('Unable to reach password reset service.', code='firebase_unreachable', http_status=503) from exc


def change_tools_user_password(*, profile: ToolsUserProfile, current_password: str, new_password: str, ip_address: str | None) -> None:
    if not current_password or not new_password:
        raise ToolsAuthError('Current and new passwords are required.', code='missing_credentials', http_status=400)
    if len(new_password) < 8 or not new_password.strip() or not re.search(r'[A-Za-z]', new_password) or not re.search(r'\d', new_password):
        raise ToolsAuthError(
            'New password must be at least 8 characters and include letters and numbers.',
            code='weak_password',
            http_status=400,
        )

    id_token = _firebase_rest_sign_in(profile.email, current_password)
    try:
        claims = verify_firebase_id_token(id_token)
    except FirebaseVerificationError as exc:
        raise ToolsAuthError('Reauthentication failed.', code=exc.code, http_status=401) from exc

    if claims['uid'] != profile.user_uid:
        raise ToolsAuthError('Account verification mismatch.', code='uid_mismatch', http_status=403)

    try:
        update_firebase_user_password(profile.user_uid, new_password)
    except Exception as exc:
        raise ToolsAuthError('Unable to update Firebase password.', code='password_update_failed', http_status=502) from exc

    log_tools_event(
        event_type='password_changed',
        target_ref=mask_email(profile.email),
        actor_uid=profile.user_uid,
        detail='Tools user updated password after Firebase reauthentication',
        ip_address=ip_address,
    )


def establish_tools_session(request, profile: ToolsUserProfile, ip_address: str | None):
    request.session.cycle_key()
    now = timezone.now()
    request.session[TOOLS_SESSION_UID] = profile.user_uid
    request.session[TOOLS_SESSION_EMAIL] = profile.email
    request.session[TOOLS_SESSION_NAME] = profile.full_name
    request.session[TOOLS_SESSION_LOGIN_AT] = now.timestamp()
    request.session.modified = True

    profile.last_login_at = now
    profile.save(update_fields=['last_login_at', 'updated_at'])

    log_tools_event(
        event_type='login_success',
        target_ref=mask_email(profile.email),
        actor_uid=profile.user_uid,
        detail='Signed into Tools Portal',
        ip_address=ip_address,
    )


def get_authenticated_tools_user(request) -> ToolsUserProfile | None:
    uid = request.session.get(TOOLS_SESSION_UID)
    login_ts = request.session.get(TOOLS_SESSION_LOGIN_AT)
    if not uid or not login_ts:
        return None

    timeout_seconds = int(getattr(settings, 'TOOLS_SESSION_TIMEOUT_SECONDS', 600))
    now_ts = timezone.now().timestamp()
    if (now_ts - float(login_ts)) > timeout_seconds:
        clear_tools_session(request)
        return None

    profile = ToolsUserProfile.objects.filter(user_uid=uid, is_active=True).first()
    if not profile:
        clear_tools_session(request)
        return None
    return profile


def clear_tools_session(request):
    for key in (TOOLS_SESSION_UID, TOOLS_SESSION_EMAIL, TOOLS_SESSION_NAME, TOOLS_SESSION_LOGIN_AT):
        request.session.pop(key, None)
    request.session.modified = True
