import hmac
import re
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email, validate_slug
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.text import slugify
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from .auth_service import log_tools_event
from .firebase_service import (
    FirebaseVerificationError,
    create_firebase_user,
    delete_firebase_user,
    get_firebase_user_by_email,
)
from .models import PortalTool, ToolsAuditLog, ToolsUserProfile
from .tool_storage import ToolPackageError, cleanup_tool_dir, commit_staged_tool, validate_and_stage_tool_upload


def _parse_bool(val, default=True):
    if val is None or val == '':
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ('1', 'true', 'yes', 'on')


def _actor_uid(request) -> str:
    return (request.META.get('HTTP_X_ADMIN_ACTOR_UID') or '').strip()[:128]


def _actor_ip(request) -> str | None:
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _serialize_user(obj: ToolsUserProfile) -> dict:
    return {
        'id': obj.id,
        'user_uid': obj.user_uid,
        'user_code': obj.user_code,
        'full_name': obj.full_name,
        'email': obj.email,
        'mobile_number': obj.mobile_number,
        'is_active': obj.is_active,
        'notes': obj.notes,
        'last_login_at': obj.last_login_at.isoformat() if obj.last_login_at else None,
        'created_by_uid': obj.created_by_uid,
        'created_at': obj.created_at.isoformat(),
        'updated_at': obj.updated_at.isoformat(),
    }


def _serialize_tool(obj: PortalTool) -> dict:
    base = getattr(settings, 'TOOLS_PUBLIC_URL', '').rstrip('/')
    open_url = f'{base}/t/{obj.slug}/' if base else f'/t/{obj.slug}/'
    return {
        'id': obj.id,
        'name': obj.name,
        'slug': obj.slug,
        'description': obj.description,
        'icon': obj.icon,
        'legacy_route': obj.legacy_route,
        'entrypoint': obj.entrypoint,
        'package_type': obj.package_type,
        'package_size_bytes': obj.package_size_bytes,
        'file_count': obj.file_count,
        'display_order': obj.display_order,
        'is_active': obj.is_active,
        'open_url': open_url,
        'created_by_uid': obj.created_by_uid,
        'created_at': obj.created_at.isoformat(),
        'updated_at': obj.updated_at.isoformat(),
    }


def _serialize_log(obj: ToolsAuditLog) -> dict:
    return {
        'id': obj.id,
        'actor_uid': obj.actor_uid,
        'target_ref': obj.target_ref,
        'masked_email': obj.target_ref,
        'event_type': obj.event_type,
        'detail': obj.detail,
        'ip_address': obj.ip_address,
        'created_at': obj.created_at.isoformat(),
    }


def _paginate(qs, request, serializer_fn):
    try:
        page = max(1, int(request.query_params.get('page', 1)))
    except ValueError:
        page = 1
    try:
        page_size = min(100, max(1, int(request.query_params.get('page_size', 20))))
    except ValueError:
        page_size = 20

    total = qs.count()
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    items = [serializer_fn(x) for x in qs[start:start + page_size]]
    return {
        'ok': True,
        'results': items,
        'count': total,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
    }


class InternalServiceSecretPermission(BasePermission):
    """Authenticate strictly via server-to-server X-Tools-Service-Secret header."""

    message = 'Unauthorized internal service request.'

    def has_permission(self, request, view):
        expected = getattr(settings, 'TOOLS_INTERNAL_API_SECRET', '') or ''
        supplied = request.META.get('HTTP_X_TOOLS_SERVICE_SECRET', '') or ''
        if not expected or not supplied:
            return False
        return hmac.compare_digest(expected.encode('utf-8'), supplied.encode('utf-8'))


class BaseInternalAPIView(APIView):
    authentication_classes = []
    permission_classes = [InternalServiceSecretPermission]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def initial(self, request, *args, **kwargs):
        if not (getattr(settings, 'TOOLS_INTERNAL_API_SECRET', '') or ''):
            self.permission_denied(
                request,
                message='TOOLS_INTERNAL_API_SECRET is not configured on the Tools service.',
                code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        super().initial(request, *args, **kwargs)


class InternalToolsUserAPIView(BaseInternalAPIView):
    def get(self, request, pk: int = None):
        if pk is not None:
            obj = ToolsUserProfile.objects.filter(pk=pk).first()
            if not obj:
                return Response({'ok': False, 'message': 'Tools user not found.'}, status=status.HTTP_404_NOT_FOUND)
            return Response({'ok': True, 'data': _serialize_user(obj)})

        qs = ToolsUserProfile.objects.all()
        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(user_code__icontains=q)
                | Q(full_name__icontains=q)
                | Q(email__icontains=q)
                | Q(mobile_number__icontains=q)
            )
        return Response(_paginate(qs, request, _serialize_user))

    def post(self, request, pk: int = None):
        raw = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)

        def _pop_str(key):
            val = raw.pop(key, '')
            if isinstance(val, list):
                val = val[0] if val else ''
            return val if isinstance(val, str) else str(val or '')

        password = _pop_str('password')
        confirm_password = _pop_str('confirm_password')
        provisioning_mode = (_pop_str('provisioning_mode') or 'create').strip().lower()
        raw.pop('user_uid', None)

        if provisioning_mode not in ('create', 'link'):
            return Response(
                {'ok': False, 'message': 'Invalid account setup mode. Choose "create" or "link".'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        full_name = (raw.get('full_name') or '').strip()
        email = (raw.get('email') or '').strip().lower()
        mobile_number = (raw.get('mobile_number') or '').strip()[:24]
        notes = (raw.get('notes') or '').strip()
        is_active = _parse_bool(raw.get('is_active'), default=True)

        if provisioning_mode == 'create' and not full_name:
            return Response({'ok': False, 'message': 'Full name is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_email(email)
        except DjangoValidationError:
            return Response({'ok': False, 'message': 'Please enter a valid email address.'}, status=status.HTTP_400_BAD_REQUEST)

        if ToolsUserProfile.objects.filter(email__iexact=email).exists():
            return Response(
                {'ok': False, 'code': 'duplicate_tools_user_email', 'message': 'A Tools user account with this email already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if provisioning_mode == 'link':
            try:
                fb_user = get_firebase_user_by_email(email)
            except FirebaseVerificationError as exc:
                if exc.code == 'user_not_found':
                    http_status = status.HTTP_404_NOT_FOUND
                elif exc.code == 'invalid_email':
                    http_status = status.HTTP_400_BAD_REQUEST
                elif exc.code in ('sdk_missing', 'not_configured', 'missing_service_account'):
                    http_status = status.HTTP_503_SERVICE_UNAVAILABLE
                else:
                    http_status = status.HTTP_502_BAD_GATEWAY
                return Response({'ok': False, 'code': exc.code, 'message': str(exc)}, status=http_status)

            if fb_user.get('disabled'):
                return Response(
                    {
                        'ok': False,
                        'code': 'firebase_account_disabled',
                        'message': 'This existing Firebase Authentication account is disabled and cannot be linked.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if ToolsUserProfile.objects.filter(Q(user_uid=fb_user['uid']) | Q(email__iexact=fb_user['email'])).exists():
                return Response(
                    {
                        'ok': False,
                        'code': 'duplicate_tools_user_uid',
                        'message': 'This Firebase Authentication account is already linked to a Tools user profile.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            resolved_name = (full_name or fb_user.get('display_name') or fb_user['email'].split('@', 1)[0])[:140]
            try:
                obj = ToolsUserProfile.objects.create(
                    user_uid=fb_user['uid'],
                    full_name=resolved_name,
                    email=fb_user['email'],
                    mobile_number=mobile_number,
                    is_active=is_active,
                    notes=notes,
                    created_by_uid=_actor_uid(request),
                )
            except IntegrityError:
                return Response(
                    {
                        'ok': False,
                        'code': 'duplicate_tools_user_uid',
                        'message': 'This Firebase Authentication account is already linked to a Tools user profile.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            log_tools_event(
                event_type='user_created',
                target_ref=obj.user_code,
                actor_uid=_actor_uid(request),
                detail=f'Linked existing Firebase account {obj.user_code} (active={obj.is_active})',
                ip_address=_actor_ip(request),
            )
            return Response({'ok': True, 'data': _serialize_user(obj)}, status=status.HTTP_201_CREATED)

        if not password or not confirm_password:
            return Response({'ok': False, 'message': 'Initial password and confirm password are required.'}, status=status.HTTP_400_BAD_REQUEST)
        if password != confirm_password:
            return Response({'ok': False, 'message': 'Initial password and confirm password do not match.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(password) < 8 or not password.strip() or not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            return Response(
                {'ok': False, 'message': 'Initial password must be at least 8 characters long and include letters and numbers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            fb_user = create_firebase_user(
                email=email,
                password=password,
                display_name=full_name,
                disabled=not is_active,
            )
        except FirebaseVerificationError as exc:
            if exc.code in ('email_already_exists', 'invalid_password', 'invalid_email'):
                http_status = status.HTTP_400_BAD_REQUEST
            elif exc.code in ('sdk_missing', 'not_configured', 'missing_service_account'):
                http_status = status.HTTP_503_SERVICE_UNAVAILABLE
            else:
                http_status = status.HTTP_502_BAD_GATEWAY
            return Response({'ok': False, 'code': exc.code, 'message': str(exc)}, status=http_status)

        created_uid = fb_user['uid']
        try:
            if ToolsUserProfile.objects.filter(user_uid=created_uid).exists():
                raise IntegrityError('Duplicate Firebase UID profile.')
            obj = ToolsUserProfile.objects.create(
                user_uid=created_uid,
                full_name=full_name,
                email=fb_user['email'],
                mobile_number=mobile_number,
                is_active=is_active,
                notes=notes,
                created_by_uid=_actor_uid(request),
            )
        except Exception:
            try:
                delete_firebase_user(created_uid)
            except Exception:
                pass
            return Response(
                {'ok': False, 'message': 'Could not save Tools user profile. The newly created Firebase account was rolled back.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        log_tools_event(
            event_type='user_created',
            target_ref=obj.user_code,
            actor_uid=_actor_uid(request),
            detail=f'Created Firebase & Tools profile {obj.user_code} (active={obj.is_active})',
            ip_address=_actor_ip(request),
        )
        return Response({'ok': True, 'data': _serialize_user(obj)}, status=status.HTTP_201_CREATED)

    def patch(self, request, pk: int):
        obj = ToolsUserProfile.objects.filter(pk=pk).first()
        if not obj:
            return Response({'ok': False, 'message': 'Tools user not found.'}, status=status.HTTP_404_NOT_FOUND)

        prev_active = obj.is_active
        if 'full_name' in request.data:
            name = (request.data.get('full_name') or '').strip()
            if not name:
                return Response({'ok': False, 'message': 'Full name cannot be blank.'}, status=status.HTTP_400_BAD_REQUEST)
            obj.full_name = name[:140]
        if 'mobile_number' in request.data:
            obj.mobile_number = (request.data.get('mobile_number') or '').strip()[:24]
        if 'notes' in request.data:
            obj.notes = (request.data.get('notes') or '').strip()
        if 'is_active' in request.data:
            obj.is_active = _parse_bool(request.data.get('is_active'), default=obj.is_active)

        obj.save()
        ev = 'user_disabled' if (prev_active and not obj.is_active) else 'user_updated'
        log_tools_event(
            event_type=ev,
            target_ref=obj.user_code,
            actor_uid=_actor_uid(request),
            detail=f'Updated Tools user {obj.user_code} (active={obj.is_active})',
            ip_address=_actor_ip(request),
        )
        return Response({'ok': True, 'data': _serialize_user(obj)})

    def put(self, request, pk: int):
        return self.patch(request, pk)

    def delete(self, request, pk: int):
        return Response(
            {'ok': False, 'message': 'Disable Tools user accounts instead of deleting them to preserve audit history.'},
            status=status.HTTP_400_BAD_REQUEST,
        )


class InternalPortalToolAPIView(BaseInternalAPIView):
    def get(self, request, pk: int = None):
        if pk is not None:
            obj = PortalTool.objects.filter(pk=pk).first()
            if not obj:
                return Response({'ok': False, 'message': 'Tool not found.'}, status=status.HTTP_404_NOT_FOUND)
            return Response({'ok': True, 'data': _serialize_tool(obj)})

        qs = PortalTool.objects.all()
        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(slug__icontains=q)
                | Q(description__icontains=q)
                | Q(legacy_route__icontains=q)
            )
        return Response(_paginate(qs, request, _serialize_tool))

    def post(self, request, pk: int = None):
        name = (request.data.get('name') or '').strip()
        raw_slug = (request.data.get('slug') or '').strip().lower()
        slug = raw_slug or slugify(name)[:100]
        description = (request.data.get('description') or '').strip()
        icon = (request.data.get('icon') or 'build').strip()[:60] or 'build'
        is_active = _parse_bool(request.data.get('is_active'), default=True)
        try:
            display_order = max(1, int(request.data.get('display_order') or 1))
        except (TypeError, ValueError):
            display_order = 1

        if not name:
            return Response({'ok': False, 'message': 'Tool name is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if not slug:
            return Response({'ok': False, 'message': 'A valid unique slug is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_slug(slug)
        except DjangoValidationError:
            return Response(
                {'ok': False, 'message': 'Slug may only contain letters, numbers, hyphens, or underscores.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if PortalTool.objects.filter(slug__iexact=slug).exists():
            return Response(
                {'ok': False, 'message': f'A tool with slug "{slug}" already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        upload = request.FILES.get('package')
        if not upload:
            return Response(
                {'ok': False, 'message': 'Please upload an .html/.htm tool file or validated .zip package.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            staged = validate_and_stage_tool_upload(upload)
        except ToolPackageError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        final_rel = ''
        try:
            with transaction.atomic():
                final_rel = commit_staged_tool(staged['stage_dir'], slug)
                tool = PortalTool.objects.create(
                    name=name,
                    slug=slug,
                    description=description,
                    icon=icon,
                    storage_dir=final_rel,
                    entrypoint=staged['entrypoint'],
                    package_type=staged['package_type'],
                    package_size_bytes=staged['total_bytes'],
                    file_count=staged['file_count'],
                    display_order=display_order,
                    is_active=is_active,
                    created_by_uid=_actor_uid(request),
                )
        except IntegrityError:
            cleanup_tool_dir(staged['stage_dir'])
            cleanup_tool_dir(final_rel)
            return Response(
                {'ok': False, 'message': f'A tool with slug "{slug}" already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception:
            cleanup_tool_dir(staged['stage_dir'])
            cleanup_tool_dir(final_rel)
            return Response(
                {'ok': False, 'message': 'Could not publish tool package cleanly.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        log_tools_event(
            event_type='tool_published',
            target_ref=tool.slug,
            actor_uid=_actor_uid(request),
            detail=f'Published tool "{tool.name}" ({tool.package_type}, {tool.file_count} file(s))',
            ip_address=_actor_ip(request),
        )
        return Response({'ok': True, 'data': _serialize_tool(tool)}, status=status.HTTP_201_CREATED)

    def patch(self, request, pk: int):
        tool = PortalTool.objects.filter(pk=pk).first()
        if not tool:
            return Response({'ok': False, 'message': 'Tool not found.'}, status=status.HTTP_404_NOT_FOUND)

        name = (request.data.get('name') if 'name' in request.data else tool.name) or ''
        name = name.strip()
        if not name:
            return Response({'ok': False, 'message': 'Tool name cannot be blank.'}, status=status.HTTP_400_BAD_REQUEST)

        new_slug = (request.data.get('slug') if 'slug' in request.data else tool.slug) or ''
        new_slug = new_slug.strip().lower()
        try:
            validate_slug(new_slug)
        except DjangoValidationError:
            return Response(
                {'ok': False, 'message': 'Slug may only contain letters, numbers, hyphens, or underscores.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if PortalTool.objects.filter(slug__iexact=new_slug).exclude(pk=tool.pk).exists():
            return Response(
                {'ok': False, 'message': f'Another tool already uses slug "{new_slug}".'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        prev_active = tool.is_active
        new_active = _parse_bool(request.data.get('is_active'), default=tool.is_active) if 'is_active' in request.data else tool.is_active
        description = (request.data.get('description') if 'description' in request.data else tool.description) or ''
        icon = ((request.data.get('icon') if 'icon' in request.data else tool.icon) or 'build').strip()[:60] or 'build'
        try:
            display_order = max(1, int(request.data.get('display_order') if 'display_order' in request.data else tool.display_order))
        except (TypeError, ValueError):
            display_order = tool.display_order

        upload = request.FILES.get('package')
        staged = None
        if upload:
            try:
                staged = validate_and_stage_tool_upload(upload)
            except ToolPackageError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        old_storage_dir = tool.storage_dir
        new_rel = ''
        try:
            with transaction.atomic():
                tool.name = name
                tool.slug = new_slug
                tool.description = description.strip()
                tool.icon = icon
                tool.display_order = display_order
                tool.is_active = new_active
                if staged:
                    new_rel = commit_staged_tool(staged['stage_dir'], new_slug)
                    tool.storage_dir = new_rel
                    tool.entrypoint = staged['entrypoint']
                    tool.package_type = staged['package_type']
                    tool.package_size_bytes = staged['total_bytes']
                    tool.file_count = staged['file_count']
                tool.save()
        except Exception:
            if staged:
                cleanup_tool_dir(staged['stage_dir'])
            cleanup_tool_dir(new_rel)
            return Response(
                {'ok': False, 'message': 'Unable to update tool record safely.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if staged and old_storage_dir and old_storage_dir != tool.storage_dir:
            cleanup_tool_dir(old_storage_dir)

        ev = 'tool_deactivated' if (prev_active and not tool.is_active) else 'tool_updated'
        log_tools_event(
            event_type=ev,
            target_ref=tool.slug,
            actor_uid=_actor_uid(request),
            detail=f'{ev.replace("_", " ").title()}: "{tool.name}" (active={tool.is_active})',
            ip_address=_actor_ip(request),
        )
        return Response({'ok': True, 'data': _serialize_tool(tool)})

    def put(self, request, pk: int):
        return self.patch(request, pk)

    def delete(self, request, pk: int):
        tool = PortalTool.objects.filter(pk=pk).first()
        if not tool:
            return Response({'ok': False, 'message': 'Tool not found.'}, status=status.HTTP_404_NOT_FOUND)
        old_dir = tool.storage_dir
        slug = tool.slug
        tool.delete()
        cleanup_tool_dir(old_dir)
        log_tools_event(
            event_type='tool_deleted',
            target_ref=slug,
            actor_uid=_actor_uid(request),
            detail=f'Deleted tool {slug}',
            ip_address=_actor_ip(request),
        )
        return Response({'ok': True})


class InternalToolsLogsAPIView(BaseInternalAPIView):
    def get(self, request):
        qs = ToolsAuditLog.objects.all()
        ev = (request.query_params.get('event_type') or '').strip()
        if ev and ev != 'all':
            qs = qs.filter(event_type=ev)
        return Response(_paginate(qs, request, _serialize_log))
