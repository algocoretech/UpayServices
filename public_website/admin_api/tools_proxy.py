"""Server-to-server HTTP proxy from public_website/admin_api to the standalone tools/ service."""

import requests
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response

from .auth_service import get_client_ip


def proxy_tools_request(request, upstream_path: str, timeout: int = 15):
    """
    Forward an authenticated Admin Panel RBAC request to the standalone tools/ Django service.

    Attaches X-Tools-Service-Secret and actor audit headers exclusively on the server side.
    Returns (Response, parsed_payload_or_None).
    """
    base_url = (getattr(settings, 'TOOLS_SERVICE_URL', '') or '').strip().rstrip('/')
    secret = (getattr(settings, 'TOOLS_INTERNAL_API_SECRET', '') or '').strip()

    if not base_url or not secret:
        return (
            Response(
                {'ok': False, 'message': 'Standalone Tools service integration is not configured on the backend.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            ),
            None,
        )

    url = f'{base_url}/{upstream_path.lstrip("/")}'
    profile = getattr(request, 'admin_profile', None)
    headers = {
        'X-Tools-Service-Secret': secret,
        'X-Admin-Actor-UID': getattr(profile, 'user_uid', '') or '',
        'X-Admin-Actor-Name': getattr(profile, 'full_name', '') or '',
        'X-Admin-Actor-Role': getattr(profile, 'role', '') or '',
    }
    client_ip = get_client_ip(request)
    if client_ip:
        headers['X-Forwarded-For'] = client_ip

    req_kwargs = {
        'headers': headers,
        'timeout': timeout,
    }
    if request.query_params:
        req_kwargs['params'] = request.query_params.dict()

    method = request.method.upper()
    if method in ('POST', 'PUT', 'PATCH'):
        if request.FILES:
            files_payload = {}
            for field_name, uploaded in request.FILES.items():
                try:
                    uploaded.seek(0)
                except Exception:
                    pass
                files_payload[field_name] = (
                    uploaded.name,
                    uploaded.file,
                    getattr(uploaded, 'content_type', None) or 'application/octet-stream',
                )
            data_payload = {}
            for key in request.data.keys():
                if key in request.FILES:
                    continue
                val = request.data.get(key)
                if val is not None:
                    data_payload[key] = str(val)
            req_kwargs['files'] = files_payload
            req_kwargs['data'] = data_payload
        else:
            req_kwargs['json'] = request.data

    try:
        upstream_resp = requests.request(method=method, url=url, **req_kwargs)
    except requests.RequestException:
        return (
            Response(
                {'ok': False, 'message': 'Unable to reach the standalone Tools service.'},
                status=status.HTTP_502_BAD_GATEWAY,
            ),
            None,
        )

    try:
        payload = upstream_resp.json()
    except ValueError:
        payload = {
            'ok': 200 <= upstream_resp.status_code < 300,
            'message': 'Invalid response received from the Tools service.',
        }

    return Response(payload, status=upstream_resp.status_code), payload
