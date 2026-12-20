from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .auth_service import (
    clear_pending_challenge_cookie,
    clear_trusted_device_cookie,
    create_and_send_verification,
    establish_django_session,
    get_client_ip,
    get_valid_trusted_device,
    log_admin_action,
    mask_email,
    register_trusted_device_for_verification,
    set_pending_challenge_cookie,
    set_trusted_device_cookie,
    sha256_hex,
)
from .authentication import AdminSessionAuthentication
from .cloudinary_service import (
    CloudinaryConfigError,
    CloudinaryUploadError,
    ImageValidationError,
    resign_cloudinary_url_if_authenticated,
    upload_image_to_cloudinary,
    validate_image_upload,
)
from .email_service import EmailDeliveryError
from .firebase_service import FirebaseVerificationError, verify_firebase_id_token
from .models import AdminUserProfile, LoginSession, LoginVerification, TrustedDevice
from .permissions import IsAuthenticatedAdmin, get_effective_permissions


def _serialize_me(profile: AdminUserProfile) -> dict:
    return {
        'id': profile.id,
        'user_uid': profile.user_uid,
        'user_code': profile.user_code,
        'full_name': profile.full_name,
        'email': profile.email,
        'mobile_number': profile.mobile_number,
        'photo_url': resign_cloudinary_url_if_authenticated(profile.resolved_photo_url),
        'role': profile.role,
        'module_permissions': profile.module_permissions,
        'effective_permissions': get_effective_permissions(profile),
        'is_active': profile.is_active,
        'last_login_at': profile.last_login_at.isoformat() if profile.last_login_at else None,
    }


class AdminCsrfAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'ok': True, 'csrfToken': get_token(request)})


class AdminLoginAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'admin_login'

    def post(self, request):
        id_token = request.data.get('id_token', '')
        ip = get_client_ip(request)
        try:
            claims = verify_firebase_id_token(id_token)
        except FirebaseVerificationError as exc:
            return Response({'ok': False, 'code': exc.code, 'message': str(exc)}, status=status.HTTP_401_UNAUTHORIZED)

        if not claims['email_verified']:
            log_admin_action(
                profile=None,
                action=f"Blocked unverified email sign-in ({mask_email(claims['email'])})",
                action_type='auth',
                target_module='Authentication',
                outcome='Denied',
                ip_address=ip,
            )
            return Response(
                {
                    'ok': False,
                    'code': 'email_not_verified',
                    'message': 'Please verify your email address in Firebase before signing in.',
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Match authorized AdminUserProfile by UID, or bind pre-provisioned email invitation on first login
        profile = AdminUserProfile.objects.filter(user_uid=claims['uid']).first()
        if not profile:
            invited = AdminUserProfile.objects.filter(email__iexact=claims['email'], user_uid__startswith='pending:').first()
            if invited:
                invited.user_uid = claims['uid']
                invited.save(update_fields=['user_uid', 'updated_at'])
                profile = invited

        if not profile:
            log_admin_action(
                profile=None,
                action=f"Unauthorized login attempt ({mask_email(claims['email'])})",
                action_type='auth',
                target_module='Authentication',
                outcome='Denied',
                ip_address=ip,
            )
            return Response(
                {
                    'ok': False,
                    'code': 'not_authorized',
                    'message': 'Your account is not authorized to access the UPAY SERVICES Admin Panel.',
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not profile.is_active:
            log_admin_action(
                profile=profile,
                action='Disabled account login attempt',
                action_type='auth',
                target_module='Authentication',
                outcome='Denied',
                ip_address=ip,
            )
            return Response(
                {
                    'ok': False,
                    'code': 'account_disabled',
                    'message': 'Your administrator account is currently disabled. Contact Super Admin.',
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Check trusted-device HttpOnly cookie
        cookie_name = getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device')
        raw_device_token = request.COOKIES.get(cookie_name, '')
        trusted_device = get_valid_trusted_device(profile.user_uid, raw_device_token)

        if trusted_device:
            establish_django_session(request, profile, device=trusted_device)
            log_admin_action(
                profile=profile,
                action=f'Signed in via trusted device ({trusted_device.device_name})',
                action_type='auth',
                target_module='Authentication',
                target_ref=f'DEV-{trusted_device.id}',
                outcome='Success',
                ip_address=ip,
            )
            return Response({'ok': True, 'status': 'authenticated', 'user': _serialize_me(profile)})

        # Require single-use Resend email link verification (first login, new device, or >7 days)
        ua = request.META.get('HTTP_USER_AGENT', '')
        try:
            verification = create_and_send_verification(profile=profile, ua=ua, purpose='device_trust')
        except EmailDeliveryError as exc:
            return Response(
                {'ok': False, 'code': 'email_delivery_failed', 'message': str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        log_admin_action(
            profile=profile,
            action='Issued device verification email',
            action_type='auth',
            target_module='Authentication',
            outcome='Pending',
            ip_address=ip,
        )

        resp = Response({
            'ok': True,
            'status': 'verification_required',
            'masked_email': mask_email(profile.email),
            'expires_in_minutes': getattr(settings, 'DEVICE_VERIFICATION_EXPIRY_MINUTES', 10),
        })
        set_pending_challenge_cookie(resp, verification.pending_challenge_id)
        return resp


class AdminVerificationStatusAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
        challenge_id = request.COOKIES.get(cookie_name, '')
        if not challenge_id:
            return Response(
                {'ok': False, 'status': 'missing', 'message': 'No pending verification challenge found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        verification = LoginVerification.objects.filter(pending_challenge_id=challenge_id).first()
        if not verification:
            return Response(
                {'ok': False, 'status': 'missing', 'message': 'Pending verification challenge not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        profile = AdminUserProfile.objects.filter(user_uid=verification.user_uid).first()
        masked = mask_email(profile.email) if profile else '***'
        now = timezone.now()

        if verification.challenge_completed:
            return Response({'ok': True, 'status': 'completed', 'masked_email': masked})
        if verification.expires_at <= now:
            return Response({'ok': True, 'status': 'expired', 'masked_email': masked})
        if verification.is_used and verification.verified_at is not None:
            return Response({'ok': True, 'status': 'verified', 'masked_email': masked})
        return Response({'ok': True, 'status': 'pending', 'masked_email': masked})


class AdminResendVerificationAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'admin_resend'

    def post(self, request):
        cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
        challenge_id = request.COOKIES.get(cookie_name, '')
        if not challenge_id:
            return Response(
                {'ok': False, 'message': 'No pending verification session. Please sign in again.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing = LoginVerification.objects.filter(pending_challenge_id=challenge_id).first()
        if not existing:
            return Response({'ok': False, 'message': 'Challenge not found.'}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        if (now - existing.last_sent_at).total_seconds() < 60:
            return Response(
                {'ok': False, 'message': 'Please wait 60 seconds before requesting another verification email.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        profile = AdminUserProfile.objects.filter(user_uid=existing.user_uid, is_active=True).first()
        if not profile:
            return Response({'ok': False, 'message': 'Account unavailable.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            new_ver = create_and_send_verification(
                profile=profile,
                ua=request.META.get('HTTP_USER_AGENT', ''),
                purpose=existing.purpose,
            )
        except EmailDeliveryError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        resp = Response({'ok': True, 'message': 'A new verification link has been sent to your email.'})
        set_pending_challenge_cookie(resp, new_ver.pending_challenge_id)
        return resp


class AdminVerifyLinkAPIView(APIView):
    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        raw_token = (request.data.get('token') or '').strip()
        if not raw_token:
            return Response({'ok': False, 'message': 'Verification token is required.'}, status=status.HTTP_400_BAD_REQUEST)

        token_hash = sha256_hex(raw_token)
        verification = LoginVerification.objects.select_for_update().filter(token_hash=token_hash).first()
        if not verification:
            return Response({'ok': False, 'message': 'Invalid verification link.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        if verification.is_used:
            verification.attempt_count += 1
            verification.save(update_fields=['attempt_count'])
            return Response(
                {'ok': False, 'message': 'This verification link has already been used.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if verification.expires_at <= now:
            verification.attempt_count += 1
            verification.save(update_fields=['attempt_count'])
            return Response(
                {'ok': False, 'message': 'This verification link has expired. Please sign in again.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        profile = AdminUserProfile.objects.filter(user_uid=verification.user_uid, is_active=True).first()
        if not profile:
            return Response({'ok': False, 'message': 'Administrator account is inactive or missing.'}, status=status.HTTP_403_FORBIDDEN)

        # Mark token single-use immediately
        verification.is_used = True
        verification.verified_at = now

        cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
        incoming_challenge = request.COOKIES.get(cookie_name, '')
        same_browser = bool(incoming_challenge and incoming_challenge == verification.pending_challenge_id)
        ip = get_client_ip(request)

        if not same_browser:
            verification.challenge_completed = False
            verification.save(update_fields=['is_used', 'verified_at', 'challenge_completed'])
            log_admin_action(
                profile=profile,
                action='Device link verified in secondary browser (session withheld)',
                action_type='auth',
                target_module='Authentication',
                outcome='Pending',
                ip_address=ip,
            )
            return Response({
                'ok': True,
                'status': 'verified_other_browser',
                'same_browser': False,
                'message': 'Link verified. Please return to the original browser where you started signing in.',
            })

        verification.challenge_completed = True
        verification.save(update_fields=['is_used', 'verified_at', 'challenge_completed'])

        device, raw_device_token = register_trusted_device_for_verification(verification)
        establish_django_session(request, profile, device=device)

        log_admin_action(
            profile=profile,
            action=f'Verified & trusted device ({device.device_name})',
            action_type='auth',
            target_module='Authentication',
            target_ref=f'DEV-{device.id}',
            outcome='Success',
            ip_address=ip,
        )

        resp = Response({
            'ok': True,
            'status': 'authenticated',
            'same_browser': True,
            'user': _serialize_me(profile),
        })
        set_trusted_device_cookie(resp, raw_device_token)
        clear_pending_challenge_cookie(resp)
        return resp


class AdminCompletePendingLoginAPIView(APIView):
    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        cookie_name = getattr(settings, 'PENDING_CHALLENGE_COOKIE_NAME', 'upay_pending_challenge')
        challenge_id = request.COOKIES.get(cookie_name, '')
        if not challenge_id:
            return Response({'ok': False, 'message': 'No pending challenge in this browser.'}, status=status.HTTP_400_BAD_REQUEST)

        verification = LoginVerification.objects.select_for_update().filter(pending_challenge_id=challenge_id).first()
        if not verification:
            return Response({'ok': False, 'message': 'Verification challenge not found.'}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        if verification.expires_at <= now:
            return Response({'ok': False, 'message': 'Verification window has expired.'}, status=status.HTTP_400_BAD_REQUEST)
        if not (verification.is_used and verification.verified_at is not None):
            return Response({'ok': False, 'message': 'Email link has not been verified yet.'}, status=status.HTTP_400_BAD_REQUEST)
        if verification.challenge_completed:
            return Response({'ok': False, 'message': 'Challenge already completed.'}, status=status.HTTP_400_BAD_REQUEST)

        profile = AdminUserProfile.objects.filter(user_uid=verification.user_uid, is_active=True).first()
        if not profile:
            return Response({'ok': False, 'message': 'Account inactive or unauthorized.'}, status=status.HTTP_403_FORBIDDEN)

        verification.challenge_completed = True
        verification.save(update_fields=['challenge_completed'])

        device, raw_device_token = register_trusted_device_for_verification(verification)
        establish_django_session(request, profile, device=device)

        log_admin_action(
            profile=profile,
            action=f'Completed device verification in initiating browser ({device.device_name})',
            action_type='auth',
            target_module='Authentication',
            target_ref=f'DEV-{device.id}',
            outcome='Success',
            ip_address=get_client_ip(request),
        )

        resp = Response({'ok': True, 'status': 'authenticated', 'user': _serialize_me(profile)})
        set_trusted_device_cookie(resp, raw_device_token)
        clear_pending_challenge_cookie(resp)
        return resp


class AdminLogoutAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        revoke_device = bool(request.data.get('revoke_device', False))
        profile = getattr(request, 'admin_profile', None)
        login_session = getattr(request, 'admin_login_session', None)
        ip = get_client_ip(request)

        if login_session:
            login_session.is_active = False
            login_session.save(update_fields=['is_active'])

        cookie_name = getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device')
        raw_device_token = request.COOKIES.get(cookie_name, '')

        if revoke_device and raw_device_token and profile:
            TrustedDevice.objects.filter(
                user_uid=profile.user_uid,
                device_token_hash=sha256_hex(raw_device_token),
            ).update(is_active=False)

        if profile:
            log_admin_action(
                profile=profile,
                action='Signed out' + (' and untrusted current device' if revoke_device else ' (kept device trust)'),
                action_type='auth',
                target_module='Authentication',
                outcome='Success',
                ip_address=ip,
            )

        request.session.flush()
        resp = Response({'ok': True, 'revoked_device': revoke_device})
        resp.delete_cookie(settings.SESSION_COOKIE_NAME, path='/')
        if revoke_device:
            clear_trusted_device_cookie(resp)
        return resp


class AdminPasswordResetAckAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'admin_password_reset_ack'

    def post(self, request):
        auth_header = (request.META.get('HTTP_AUTHORIZATION') or '').strip()
        if auth_header.lower().startswith('bearer '):
            id_token = auth_header[7:].strip()
        else:
            id_token = (request.data.get('id_token') or '').strip()

        try:
            claims = verify_firebase_id_token(id_token)
        except FirebaseVerificationError as exc:
            return Response(
                {'ok': False, 'code': exc.code, 'message': str(exc)},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        verified_uid = claims['uid']
        session_uid = request.session.get('admin_uid')
        if session_uid and session_uid != verified_uid:
            return Response(
                {'ok': False, 'message': 'Token identity does not match the active session.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Match exclusively by verified Firebase UID; ignore any client-supplied email/uid.
        # Return a uniform response even if no active AdminUserProfile matches to avoid enumeration.
        profile = AdminUserProfile.objects.filter(user_uid=verified_uid, is_active=True).first()
        resp = Response({'ok': True})
        if profile:
            TrustedDevice.objects.filter(user_uid=profile.user_uid, is_active=True).update(is_active=False)
            LoginSession.objects.filter(user_uid=profile.user_uid, is_active=True).update(is_active=False)
            log_admin_action(
                profile=profile,
                action='Revoked trusted devices and sessions after verified password reset',
                action_type='security',
                target_module='Authentication',
                outcome='Success',
                ip_address=get_client_ip(request),
            )
            if session_uid == profile.user_uid:
                request.session.flush()
                resp.delete_cookie(settings.SESSION_COOKIE_NAME, path='/')
                clear_trusted_device_cookie(resp)
        return resp


class AdminMeAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]

    def get(self, request):
        profile = request.admin_profile
        devices = TrustedDevice.objects.filter(user_uid=profile.user_uid, is_active=True).order_by('-last_used_at')
        current_hash = sha256_hex(request.COOKIES.get(getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device'), '') or '')
        device_list = [
            {
                'id': d.id,
                'device_name': d.device_name,
                'browser': d.browser,
                'operating_system': d.operating_system,
                'last_used_at': d.last_used_at.isoformat(),
                'last_verified_at': d.last_verified_at.isoformat(),
                'expires_at': d.expires_at.isoformat(),
                'is_current': bool(current_hash and d.device_token_hash == current_hash),
            }
            for d in devices
        ]
        return Response({'ok': True, 'user': _serialize_me(profile), 'trusted_devices': device_list})

    def patch(self, request):
        profile = request.admin_profile
        for field in ('full_name', 'mobile_number', 'photo_url'):
            if field in request.data:
                setattr(profile, field, (request.data.get(field) or '').strip())
        if 'photo' in request.FILES:
            try:
                validated = validate_image_upload(request.FILES['photo'])
                uploaded = upload_image_to_cloudinary(
                    file_bytes=validated['bytes'],
                    folder_key='profile',
                    admin_profile=profile,
                    ext=validated['ext'],
                )
                profile.photo_url = uploaded['url']
            except ImageValidationError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            except CloudinaryConfigError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except CloudinaryUploadError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        profile.save()
        log_admin_action(
            profile=profile,
            action='Updated own profile settings',
            action_type='updated',
            target_module='Profile Settings',
            target_ref=profile.user_code,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'user': _serialize_me(profile)})


class AdminDeviceRevokeAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]

    def post(self, request, device_id: int):
        profile = request.admin_profile
        device = TrustedDevice.objects.filter(id=device_id, user_uid=profile.user_uid).first()
        if not device:
            return Response({'ok': False, 'message': 'Trusted device not found.'}, status=status.HTTP_404_NOT_FOUND)

        device.is_active = False
        device.save(update_fields=['is_active'])
        LoginSession.objects.filter(device=device, is_active=True).update(is_active=False)

        current_hash = sha256_hex(request.COOKIES.get(getattr(settings, 'TRUSTED_DEVICE_COOKIE_NAME', 'upay_trusted_device'), '') or '')
        is_current = bool(current_hash and device.device_token_hash == current_hash)

        log_admin_action(
            profile=profile,
            action=f'Revoked trusted device ({device.device_name})',
            action_type='security',
            target_module='Profile Settings',
            target_ref=f'DEV-{device.id}',
            ip_address=get_client_ip(request),
        )

        resp = Response({'ok': True, 'revoked_current_device': is_current})
        if is_current:
            clear_trusted_device_cookie(resp)
            request.session.flush()
        return resp
