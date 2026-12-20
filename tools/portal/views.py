import json
import mimetypes
from pathlib import Path

from django.conf import settings
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .auth_service import (
    TOOLS_SESSION_LOGIN_AT,
    ToolsAuthError,
    authenticate_tools_user,
    change_tools_user_password,
    clear_tools_session,
    establish_tools_session,
    get_authenticated_tools_user,
    get_client_ip,
    log_tools_event,
    mask_email,
    send_tools_password_reset_email,
    send_verification_email_for_credentials,
)
from .models import PortalTool, ToolsUserProfile
from .tool_storage import resolve_tool_asset_path, sign_sandbox_token, verify_sandbox_token


def _add_noindex_headers(response: HttpResponse) -> HttpResponse:
    response['X-Robots-Tag'] = 'noindex, nofollow'
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
    return response


@ensure_csrf_cookie
@require_GET
def tools_login_view(request):
    profile = get_authenticated_tools_user(request)
    if profile:
        return redirect(reverse('portal:dashboard'))
    resp = render(request, 'portal/login.html', {'page_title': 'Sign In — UPAY Tools'})
    return _add_noindex_headers(resp)


@require_POST
def tools_login_api(request):
    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'message': 'Invalid request format.'}, status=400)

    email = body.get('email', '')
    password = body.get('password', '')
    ip = get_client_ip(request)

    try:
        profile, _claims = authenticate_tools_user(email=email, password=password, ip_address=ip)
    except ToolsAuthError as exc:
        payload = {'ok': False, 'code': exc.code, 'message': str(exc)}
        if exc.locked_until:
            payload['locked_until'] = exc.locked_until
            payload['lockout_tier'] = exc.tier
        resp = JsonResponse(payload, status=exc.http_status)
        if exc.retry_after:
            resp['Retry-After'] = str(exc.retry_after)
        return resp

    establish_tools_session(request, profile, ip_address=ip)
    return JsonResponse({
        'ok': True,
        'redirect_url': reverse('portal:dashboard'),
    })


@require_POST
def tools_resend_verification_api(request):
    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'message': 'Invalid request format.'}, status=400)

    try:
        send_verification_email_for_credentials(
            email=body.get('email', ''),
            password=body.get('password', ''),
            ip_address=get_client_ip(request),
        )
    except ToolsAuthError as exc:
        return JsonResponse({'ok': False, 'code': exc.code, 'message': str(exc)}, status=exc.http_status)

    return JsonResponse({
        'ok': True,
        'message': 'Verification email sent. Please verify your email inbox and sign in again.',
    })


@require_POST
def tools_forgot_password_api(request):
    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'message': 'Invalid request format.'}, status=400)

    try:
        send_tools_password_reset_email(email=body.get('email', ''))
    except ToolsAuthError as exc:
        return JsonResponse({'ok': False, 'code': exc.code, 'message': str(exc)}, status=exc.http_status)

    return JsonResponse({
        'ok': True,
        'message': 'If an account matches that email, a password reset email has been sent.',
    })


@require_POST
def tools_change_password_api(request):
    profile = get_authenticated_tools_user(request)
    if not profile:
        return JsonResponse({'ok': False, 'message': 'Authentication required.'}, status=401)

    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'message': 'Invalid request format.'}, status=400)

    cur = body.get('current_password', '')
    nw = body.get('new_password', '')
    cnf = body.get('confirm_password', '')
    if nw != cnf:
        return JsonResponse({'ok': False, 'message': 'New password and confirmation do not match.'}, status=400)

    try:
        change_tools_user_password(
            profile=profile,
            current_password=cur,
            new_password=nw,
            ip_address=get_client_ip(request),
        )
    except ToolsAuthError as exc:
        msg = 'Current password is incorrect.' if exc.code == 'invalid_credentials' else str(exc)
        http_code = 400 if exc.code == 'invalid_credentials' else exc.http_status
        return JsonResponse({'ok': False, 'code': exc.code, 'message': msg}, status=http_code)

    clear_tools_session(request)
    return JsonResponse({
        'ok': True,
        'message': 'Password updated successfully. Please sign in with your new password.',
        'redirect_url': reverse('portal:login'),
    })


@require_POST
def tools_logout_api(request):
    profile = get_authenticated_tools_user(request)
    if profile:
        log_tools_event(
            event_type='logout',
            target_ref=mask_email(profile.email),
            actor_uid=profile.user_uid,
            detail='Signed out from Tools Portal',
            ip_address=get_client_ip(request),
        )
    clear_tools_session(request)
    return JsonResponse({'ok': True, 'redirect_url': reverse('portal:login')})


@ensure_csrf_cookie
@require_GET
def tools_dashboard_view(request):
    profile = get_authenticated_tools_user(request)
    if not profile:
        return redirect(reverse('portal:login'))

    tools = PortalTool.objects.filter(is_active=True).order_by('display_order', 'name')
    timeout_seconds = int(getattr(settings, 'TOOLS_SESSION_TIMEOUT_SECONDS', 600))
    login_ts = float(request.session.get(TOOLS_SESSION_LOGIN_AT, timezone.now().timestamp()))
    remaining_seconds = max(0, int(timeout_seconds - (timezone.now().timestamp() - login_ts)))

    resp = render(
        request,
        'portal/dashboard.html',
        {
            'profile': profile,
            'tools': tools,
            'remaining_seconds': remaining_seconds,
        },
    )
    return _add_noindex_headers(resp)


def _render_tool_viewer(request, tool: PortalTool, profile: ToolsUserProfile) -> HttpResponse:
    log_tools_event(
        event_type='tool_open',
        target_ref=tool.slug,
        actor_uid=profile.user_uid,
        detail=f'Opened tool {tool.slug}',
        ip_address=get_client_ip(request),
    )
    sandbox_token = sign_sandbox_token(user_uid=profile.user_uid, tool_slug=tool.slug)
    iframe_url = reverse(
        'portal:tool_sandbox_asset',
        kwargs={'slug': tool.slug, 'token': sandbox_token, 'asset_path': tool.entrypoint},
    )
    timeout_seconds = int(getattr(settings, 'TOOLS_SESSION_TIMEOUT_SECONDS', 600))
    login_ts = float(request.session.get(TOOLS_SESSION_LOGIN_AT, timezone.now().timestamp()))
    remaining_seconds = max(0, int(timeout_seconds - (timezone.now().timestamp() - login_ts)))

    resp = render(
        request,
        'portal/tool_viewer.html',
        {
            'profile': profile,
            'tool': tool,
            'iframe_url': iframe_url,
            'remaining_seconds': remaining_seconds,
        },
    )
    return _add_noindex_headers(resp)


@ensure_csrf_cookie
@require_GET
def tool_detail_view(request, slug: str):
    profile = get_authenticated_tools_user(request)
    if not profile:
        return redirect(reverse('portal:login'))

    tool = PortalTool.objects.filter(slug=slug, is_active=True).first()
    if not tool:
        raise Http404('Tool not found or inactive.')
    return _render_tool_viewer(request, tool, profile)


@ensure_csrf_cookie
@require_GET
def legacy_tool_html_view(request, legacy_name: str):
    profile = get_authenticated_tools_user(request)
    if not profile:
        return redirect(reverse('portal:login'))

    filename = f'{legacy_name}.html'
    tool = PortalTool.objects.filter(
        Q(legacy_route=filename) | Q(slug=legacy_name),
        is_active=True,
    ).first()
    if not tool:
        raise Http404('Tool not found or inactive.')
    return redirect(reverse('portal:tool_detail', kwargs={'slug': tool.slug}))


@xframe_options_sameorigin
@require_GET
def tool_sandbox_asset_view(request, slug: str, token: str, asset_path: str):
    uid = verify_sandbox_token(token, expected_slug=slug)
    if not uid:
        return HttpResponse('Unauthorized or expired tool sandbox session.', status=403)

    if not ToolsUserProfile.objects.filter(user_uid=uid, is_active=True).exists():
        return HttpResponse('Tools user account is inactive or unauthorized.', status=403)

    tool = PortalTool.objects.filter(slug=slug, is_active=True).first()
    if not tool:
        raise Http404('Tool unavailable.')

    resolved = resolve_tool_asset_path(tool.storage_dir, asset_path)
    if not resolved:
        raise Http404('Tool asset not found.')

    mime, _ = mimetypes.guess_type(str(resolved))
    ext = resolved.suffix.lower()
    if ext in ('.html', '.htm'):
        content_type = 'text/html; charset=utf-8'
    elif ext in ('.js', '.mjs'):
        content_type = 'application/javascript; charset=utf-8'
    elif ext == '.css':
        content_type = 'text/css; charset=utf-8'
    elif ext == '.svg':
        content_type = 'image/svg+xml'
    else:
        content_type = mime or 'application/octet-stream'

    resp = FileResponse(open(resolved, 'rb'), content_type=content_type)
    resp['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
    resp['X-Content-Type-Options'] = 'nosniff'
    resp['Referrer-Policy'] = 'no-referrer'
    resp['X-Robots-Tag'] = 'noindex, nofollow'
    if ext in ('.html', '.htm'):
        resp['Content-Security-Policy'] = (
            "sandbox allow-scripts allow-forms allow-downloads allow-modals allow-popups; "
            "frame-ancestors 'self';"
        )
    else:
        resp['Content-Security-Policy'] = "frame-ancestors 'self';"
    return resp


@require_GET
def tools_logo_view(request):
    logo_path = Path(settings.BASE_DIR) / 'portal' / 'static' / 'portal' / 'logo_light.svg'
    if not logo_path.exists():
        raise Http404('Logo not found.')
    resp = FileResponse(open(logo_path, 'rb'), content_type='image/svg+xml')
    resp['Cache-Control'] = 'public, max-age=86400'
    return resp


@require_GET
def tools_logo_icon_view(request):
    icon_path = Path(settings.BASE_DIR) / 'portal' / 'static' / 'portal' / 'logo_light_icon.svg'
    if not icon_path.exists():
        raise Http404('Icon not found.')
    resp = FileResponse(open(icon_path, 'rb'), content_type='image/svg+xml')
    resp['Cache-Control'] = 'public, max-age=86400'
    return resp


@require_GET
def tools_favicon_asset_view(request, filename: str):
    if filename not in {'favicon-32x32.png', 'favicon-16x16.png', 'apple-touch-icon.png'}:
        raise Http404('Favicon asset not found.')
    icon_path = Path(settings.BASE_DIR) / 'portal' / 'static' / 'portal' / 'favicon' / filename
    if not icon_path.exists():
        raise Http404('Favicon asset not found.')
    resp = FileResponse(open(icon_path, 'rb'), content_type='image/png')
    resp['Cache-Control'] = 'public, max-age=86400'
    return resp


@require_GET
def tools_robots_txt_view(request):
    return HttpResponse('User-agent: *\nDisallow: /\n', content_type='text/plain')


@require_GET
def tools_healthz_view(request):
    """Minimal liveness probe endpoint for container healthchecks."""
    resp = HttpResponse('ok\n', content_type='text/plain')
    resp['Cache-Control'] = 'no-store'
    resp['X-Robots-Tag'] = 'noindex, nofollow'
    return resp


def _render_error(request, code: int, title: str, description: str):
    return render(
        request,
        'portal/error.html',
        {'error': {'code': code, 'title': title, 'description': description}},
        status=code,
    )


def error_400_view(request, exception=None):
    return _render_error(request, 400, 'Bad Request', 'The request could not be processed.')


def error_403_view(request, exception=None):
    return _render_error(request, 403, 'Access Forbidden', 'You are not authorized to access this Tools resource.')


def error_404_view(request, exception=None):
    return _render_error(request, 404, 'Page Not Found', 'The requested Tools page or utility does not exist.')


def error_500_view(request):
    return _render_error(request, 500, 'Internal Server Error', 'An unexpected error occurred on the Tools server.')
