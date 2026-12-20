from datetime import timedelta
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .services import (
    get_active_lockout,
    is_valid_app_number_format,
    is_valid_mobile_format,
    normalize_app_number,
    normalize_mobile,
    verify_application,
)

SESSION_STEP1_APP = 'tracking_step1_app_number'
SESSION_VERIFIED_RECORD = 'tracking_verified_record'
SESSION_VERIFIED_EXPIRY = 'tracking_verified_expires_at'
SESSION_LOCKOUT_STATE = 'tracking_lockout_state'
SESSION_FLOW = 'tracking_flow'


class TrackingInitAPIView(APIView):
    """Flow A Step 1: validate Application Number format and store locked reference in session."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'tracking'

    def post(self, request):
        raw_app = request.data.get('application_number', '')
        norm_app = normalize_app_number(raw_app)

        if not is_valid_app_number_format(norm_app):
            return Response(
                {
                    'ok': False,
                    'message': 'Please enter a valid Application Number (e.g., UPAY-2026-1042).',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        active_lock = get_active_lockout(app_number=norm_app)
        if active_lock:
            request.session[SESSION_LOCKOUT_STATE] = {
                'tier': active_lock.lockout_tier,
                'locked_until': active_lock.locked_until.isoformat(),
            }
            request.session.modified = True
            return Response(
                {
                    'ok': False,
                    'outcome': 'locked',
                    'redirect_url': '/track/lockout/',
                    'lockout_tier': active_lock.lockout_tier,
                    'locked_until': active_lock.locked_until.isoformat(),
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        request.session[SESSION_STEP1_APP] = norm_app
        request.session[SESSION_FLOW] = 'flow_a'
        request.session.pop(SESSION_VERIFIED_RECORD, None)
        request.session.pop(SESSION_VERIFIED_EXPIRY, None)
        request.session.modified = True

        return Response({
            'ok': True,
            'application_number': norm_app,
            'redirect_url': '/track/verify/',
        })


class TrackingVerifyAPIView(APIView):
    """Shared verification endpoint for Flow A (locked Step 2) and Flow B (editable header Track)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'tracking'

    def post(self, request):
        flow = request.data.get('flow', 'flow_b')
        consent = request.data.get('consent', False)
        if consent not in (True, 'true', 'True', '1', 1, 'on'):
            return Response(
                {
                    'ok': False,
                    'message': 'Please confirm that you are the applicant or an authorised representative.',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if flow == 'flow_a':
            norm_app = request.session.get(SESSION_STEP1_APP, '')
            if not norm_app:
                return Response(
                    {
                        'ok': False,
                        'message': 'Your tracking session has expired. Please enter your Application Number again.',
                        'redirect_url': '/',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            norm_app = normalize_app_number(request.data.get('application_number', ''))
            if not is_valid_app_number_format(norm_app):
                return Response(
                    {
                        'ok': False,
                        'message': 'Please enter a valid Application Number.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        norm_mob = normalize_mobile(request.data.get('mobile_number', ''))
        if not is_valid_mobile_format(norm_mob):
            return Response(
                {
                    'ok': False,
                    'message': 'Please enter a valid 10-digit mobile number.',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.session[SESSION_FLOW] = flow
        result = verify_application(
            norm_app,
            norm_mob,
            flow=flow,
            client_ip=request.META.get('REMOTE_ADDR'),
        )

        if result['status'] == 'verified':
            application_data = result['application']
            request.session[SESSION_VERIFIED_RECORD] = application_data
            request.session[SESSION_VERIFIED_EXPIRY] = (
                timezone.now() + timedelta(minutes=15)
            ).isoformat()
            request.session.pop(SESSION_LOCKOUT_STATE, None)
            request.session.modified = True
            return Response({
                'ok': True,
                'outcome': 'verified',
                'redirect_url': '/track/status/',
                'application': application_data,
            })

        if result['status'] == 'locked':
            request.session[SESSION_LOCKOUT_STATE] = {
                'tier': result['lockout_tier'],
                'locked_until': result['locked_until'].isoformat(),
            }
            request.session.pop(SESSION_VERIFIED_RECORD, None)
            request.session.modified = True
            return Response(
                {
                    'ok': False,
                    'outcome': 'locked',
                    'redirect_url': '/track/lockout/',
                    'lockout_tier': result['lockout_tier'],
                    'locked_until': result['locked_until'].isoformat(),
                    'message': 'Tracking access has been temporarily paused due to repeated unsuccessful attempts.',
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        if result['status'] == 'external_error':
            return Response(
                {
                    'ok': False,
                    'outcome': 'external_error',
                    'message': 'Application tracking service is temporarily unavailable. Please try again later or contact support.',
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                'ok': False,
                'outcome': 'no_match',
                'redirect_url': '/track/no-record/',
                'attempts_remaining': result.get('attempts_remaining'),
                'message': 'We could not verify the details. Please check the information and try again.',
            },
            status=status.HTTP_404_NOT_FOUND,
        )


class TrackingResetAPIView(APIView):
    def post(self, request):
        for key in (SESSION_STEP1_APP, SESSION_VERIFIED_RECORD, SESSION_VERIFIED_EXPIRY):
            request.session.pop(key, None)
        request.session.modified = True
        return Response({'ok': True, 'redirect_url': '/'})


class TrackingStatusAPIView(APIView):
    def get(self, request):
        record = request.session.get(SESSION_VERIFIED_RECORD)
        expiry_raw = request.session.get(SESSION_VERIFIED_EXPIRY)
        if not record or not expiry_raw:
            return Response(
                {'ok': False, 'message': 'Authentication required to view application status.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            expiry_dt = timezone.datetime.fromisoformat(expiry_raw)
        except ValueError:
            return Response(
                {'ok': False, 'message': 'Invalid tracking session.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if timezone.now() > expiry_dt:
            return Response(
                {'ok': False, 'message': 'Tracking session expired. Please verify again.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response({'ok': True, 'application': record})
