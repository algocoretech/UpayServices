import hashlib
import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .email_service import send_device_verification_email
from .models import AdminAuditLog, AdminUserProfile, LoginSession, LoginVerification, TrustedDevice


def sha256_hex(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode('utf-8')).hexdigest()


def mask_email(email: str) -> str:
    if '@' not in (email or ''):
        return '***'
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        masked_local = local[0] + '*'
    else:
        masked_local = local[0] + ('*' * min(4, len(local) - 2)) + local[-1]
    return f'{masked_local}@{domain}'


def parse_user_agent(ua: str) -> tuple[str, str, str]:
    ua_str = (ua or '')[:300]
    browser = 'Unknown Browser'
    for candidate in ('Edg', 'Chrome', 'Firefox', 'Safari'):
        if candidate in ua_str:
            browser = 'Edge' if candidate == 'Edg' else candidate
            break

    os_name = 'Unknown OS'
    if 'Mac OS X' in ua_str or 'Macintosh' in ua_str:
        os_name = 'macOS'
    elif 'Windows' in ua_str:
        os_name = 'Windows'
    elif 'Linux' in ua_str:
        os_name = 'Linux'
    elif 'Android' in ua_str:
        os_name = 'Android'
    elif 'iPhone' in ua_str or 'iPad' in ua_str:
        os_name = 'iOS'

    device_name = f'{browser} on {os_name}'
    return device_name[:160], browser[:80], os_name[:80]


def get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_admin_action(
    *,
    profile: AdminUserProfile | None,
    action: str,
    action_type: str = 'updated',
    target_module: str = '',
    target_ref: str = '',
    details: str = '',
    outcome: str = 'Success',
    ip_address=None,
):
    AdminAuditLog.objects.create(
        actor_uid=profile.user_uid if profile else '',
        actor_name=profile.full_name if profile else 'System',
        actor_role=profile.role if profile else 'system',
        action=action[:255],
        action_type=action_type,
        target_module=target_module[:80],
        target_ref=target_ref[:80],
        details=details,
        outcome=outcome[:32],
        ip_address=ip_address,
    )


def get_valid_trusted_device(user_uid: str, raw_device_token: str) -> TrustedDevice | None:
    if not raw_device_token:
        return None
    now = timezone.now()
    trust_days = getattr(settings, 'DEVICE_TRUST_DAYS', 7)
    trust_cutoff = now - timedelta(days=trust_days)
    token_hash = sha256_hex(raw_device_token)
    device = TrustedDevice.objects.filter(
        user_uid=user_uid,
        device_token_hash=token_hash,
        is_active=True,
        expires_at__gt=now,
    ).first()
    if not device:
        return None
    # Enforce 7-day second-factor re-verification rule
    if device.last_verified_at < trust_cutoff:
        return None
    return device


def establish_django_session(request, profile: AdminUserProfile, device: TrustedDevice | None = None) -> LoginSession:
    now = timezone.now()
    # Ensure linked Django auth.User exists for Django session integrity
    if profile.user is None:
        User = get_user_model()
        dj_user, _ = User.objects.get_or_create(
            username=profile.user_uid[:150],
            defaults={
                'email': profile.email,
                'is_active': profile.is_active,
                'is_staff': profile.role in ('super_admin', 'admin'),
                'is_superuser': profile.role == 'super_admin',
            },
        )
        dj_user.set_unusable_password()
        dj_user.save()
        profile.user = dj_user

    profile.last_login_at = now
    profile.save(update_fields=['user', 'last_login_at', 'updated_at'])

    request.session.cycle_key()
    request.session['admin_uid'] = profile.user_uid
    request.session['admin_role'] = profile.role
    session_age = getattr(settings, 'SESSION_COOKIE_AGE', 28800)
    expires_at = now + timedelta(seconds=session_age)
    request.session.set_expiry(session_age)
    request.session.save()

    session_key = request.session.session_key
    login_session = LoginSession.objects.create(
        user_uid=profile.user_uid,
        session_identifier=session_key,
        device=device,
        ip_address=get_client_ip(request),
        last_activity_at=now,
        expires_at=expires_at,
        is_active=True,
    )
    request.session['login_session_id'] = login_session.id
    request.session.modified = True

    if device:
        device.last_used_at = now
        device.save(update_fields=['last_used_at'])

    return login_session


def create_and_send_verification(*, profile: AdminUserProfile, ua: str, purpose: str = 'device_trust') -> LoginVerification:
    now = timezone.now()
    expiry_mins = getattr(settings, 'DEVICE_VERIFICATION_EXPIRY_MINUTES', 10)
    raw_token = secrets.token_urlsafe(32)
    challenge_id = secrets.token_urlsafe(24)
    device_name, browser, os_name = parse_user_agent(ua)

    # Invalidate older unconsumed verifications for this user to keep one active challenge
    LoginVerification.objects.filter(user_uid=profile.user_uid, challenge_completed=False).update(is_used=True)

    verification = LoginVerification.objects.create(
        user_uid=profile.user_uid,
        token_hash=sha256_hex(raw_token),
        purpose=purpose,
        pending_challenge_id=challenge_id,
        device_name=device_name,
        browser=browser,
        operating_system=os_name,
        last_sent_at=now,
        expires_at=now + timedelta(minutes=expiry_mins),
    )

    base_url = getattr(settings, 'ADMIN_PANEL_BASE_URL', 'http://127.0.0.1:5500').rstrip('/')
    verify_url = f'{base_url}/verify-device.html?token={raw_token}'
    send_device_verification_email(
        to_email=profile.email,
        full_name=profile.full_name,
        verify_url=verify_url,
        expiry_minutes=expiry_mins,
    )
    return verification


@transaction.atomic
def register_trusted_device_for_verification(verification: LoginVerification) -> tuple[TrustedDevice, str]:
    now = timezone.now()
    trust_days = getattr(settings, 'DEVICE_TRUST_DAYS', 7)
    raw_device_token = secrets.token_urlsafe(36)
    device = TrustedDevice.objects.create(
        user_uid=verification.user_uid,
        device_token_hash=sha256_hex(raw_device_token),
        device_name=verification.device_name or 'Browser Device',
        browser=verification.browser,
        operating_system=verification.operating_system,
        last_used_at=now,
        last_verified_at=now,
        expires_at=now + timedelta(days=trust_days),
        is_active=True,
    )
    return device, raw_device_token


def set_trusted_device_cookie(response, raw_device_token: str):
    cookie_name = getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device')
    trust_days = getattr(settings, 'DEVICE_TRUST_DAYS', 7)
    response.set_cookie(
        cookie_name,
        raw_device_token,
        max_age=trust_days * 86400,
        httponly=True,
        secure=not settings.DEBUG,
        samesite=getattr(settings, 'SESSION_COOKIE_SAMESITE', 'Lax'),
        path='/',
    )


def clear_trusted_device_cookie(response):
    cookie_name = getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device')
    response.delete_cookie(cookie_name, path='/')


def set_pending_challenge_cookie(response, challenge_id: str):
    cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
    expiry_mins = getattr(settings, 'DEVICE_VERIFICATION_EXPIRY_MINUTES', 10)
    response.set_cookie(
        cookie_name,
        challenge_id,
        max_age=expiry_mins * 60,
        httponly=True,
        secure=not settings.DEBUG,
        samesite=getattr(settings, 'SESSION_COOKIE_SAMESITE', 'Lax'),
        path='/',
    )


def clear_pending_challenge_cookie(response):
    cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
    response.delete_cookie(cookie_name, path='/')
