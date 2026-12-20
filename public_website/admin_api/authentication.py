from django.utils import timezone
from rest_framework import authentication, exceptions
from rest_framework.authentication import CSRFCheck

from .models import AdminUserProfile, LoginSession


def _enforce_csrf(request):
    check = CSRFCheck(lambda req: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f'CSRF Failed: {reason}')


class AdminSessionAuthentication(authentication.BaseAuthentication):
    """
    Authenticates requests using the Django session + LoginSession + active AdminUserProfile.
    Enforces CSRF for unsafe HTTP methods.
    """

    def authenticate(self, request):
        django_req = request._request
        session = getattr(django_req, 'session', None)
        if not session:
            return None

        uid = session.get('admin_uid')
        login_session_id = session.get('login_session_id')
        if not uid or not login_session_id:
            return None

        if request.method not in ('GET', 'HEAD', 'OPTIONS', 'TRACE'):
            _enforce_csrf(django_req)

        now = timezone.now()
        login_session = LoginSession.objects.filter(
            id=login_session_id,
            user_uid=uid,
            session_identifier=session.session_key,
            is_active=True,
            expires_at__gt=now,
        ).first()
        if not login_session:
            return None

        profile = AdminUserProfile.objects.filter(user_uid=uid).first()
        if not profile or not profile.is_active:
            raise exceptions.AuthenticationFailed('Administrator account is inactive or unauthorized.')

        if profile.user is None or not profile.user.is_active:
            raise exceptions.AuthenticationFailed('User account is disabled.')

        # Keep LoginSession activity fresh
        if (now - login_session.last_activity_at).total_seconds() > 60:
            login_session.last_activity_at = now
            login_session.save(update_fields=['last_activity_at'])

        request.admin_profile = profile
        request.admin_login_session = login_session
        return (profile.user, profile)

    def authenticate_header(self, request):
        return 'Session'
