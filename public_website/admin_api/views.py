import csv
import re
import uuid
from datetime import timedelta
from pathlib import Path

import requests
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email, validate_slug
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from tracking.models import TrackingAccessLog, TrackingAttemptState
from website.api_views import _svg_no_cache_response
from website.certificate_template import render_certificate_svg
from website.legal_safety import find_unresolved_legal_placeholders
from website.renderers import SVGRenderer
from website.views import public_base_url
from website.models import (
    Branch,
    CertificateRecord,
    CompanyStat,
    FAQ,
    GalleryItem,
    HeroSlide,
    Inquiry,
    LegalPolicy,
    NoticeAnnouncement,
    OfferPromotion,
    RegistrationCertification,
    SEOMetadata,
    Service,
    ServiceCategory,
    SiteConfig,
    TeamMember,
    Testimonial,
)

from .auth_service import get_client_ip, log_admin_action
from .authentication import AdminSessionAuthentication
from .cloudinary_service import (
    CloudinaryConfigError,
    CloudinaryUploadError,
    ImageValidationError,
    sign_candidate_document_download_url,
    upload_candidate_document_to_cloudinary,
    upload_image_to_cloudinary,
    validate_candidate_document_upload,
    validate_image_upload,
)
from .firebase_service import FirebaseVerificationError, create_firebase_user, delete_firebase_user
from .html_sanitizer import UnsafeLetterContentError, sanitize_letter_html
from .models import (
    AdminAuditLog,
    AdminUserProfile,
    AnnualSequenceCounter,
    ApprovalRequest,
    CandidateDocument,
    CandidateLetter,
    Employee,
    Intern,
    LoginSession,
    PermissionChangeRequest,
    TrustedDevice,
)
from .permissions import (
    IsAuthenticatedAdmin,
    ModuleRBACPermission,
    SuperAdminOnly,
    UPLOAD_FOLDER_POLICY,
    can_upload_to_folder,
    get_effective_permissions,
    has_module_permission,
    sanitize_module_permissions,
    summarize_permission_changes,
)
from .serializers import (
    AdminAuditLogSerializer,
    AdminUserProfileSerializer,
    ApprovalRequestSerializer,
    BranchAdminSerializer,
    CandidateDocumentSerializer,
    CandidateLetterSerializer,
    CertificateAdminSerializer,
    CompanyStatAdminSerializer,
    EmployeeAdminSerializer,
    FAQAdminSerializer,
    GalleryItemAdminSerializer,
    HeroSlideAdminSerializer,
    InquiryAdminSerializer,
    InternAdminSerializer,
    LegalPolicyAdminSerializer,
    NoticeAdminSerializer,
    OfferAdminSerializer,
    PermissionChangeRequestSerializer,
    RegistrationAdminSerializer,
    SEOMetadataAdminSerializer,
    ServiceAdminSerializer,
    ServiceCategoryAdminSerializer,
    SiteConfigAdminSerializer,
    TeamMemberAdminSerializer,
    TestimonialAdminSerializer,
)
from .tools_proxy import proxy_tools_request
from .tracking_db import fetch_tracking_applications


def _paginate_queryset(queryset, request, serializer_class):
    try:
        page = max(1, int(request.query_params.get('page', 1)))
    except ValueError:
        page = 1
    try:
        page_size = min(100, max(1, int(request.query_params.get('page_size', 20))))
    except ValueError:
        page_size = 20

    total = queryset.count()
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    items = queryset[start:start + page_size]
    data = serializer_class(items, many=True).data
    return {
        'ok': True,
        'results': data,
        'count': total,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
    }


class BaseAdminCRUDView(APIView):
    """
    Reusable RBAC-protected CRUD list/create/detail view for Admin Panel modules.
    """

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    model = None
    serializer_class = None
    module_key = None
    module_label = ''
    search_fields = ()
    default_order = ('-id',)
    require_super_admin_for_delete = False

    def get_queryset(self, request):
        qs = self.model.objects.all()
        q = (request.query_params.get('q') or '').strip()
        if q and self.search_fields:
            query = Q()
            for field in self.search_fields:
                query |= Q(**{f'{field}__icontains': q})
            qs = qs.filter(query)
        return qs.order_by(*self.default_order)

    def get(self, request, pk=None):
        if pk is not None:
            obj = self.model.objects.filter(pk=pk).first()
            if not obj:
                return Response({'ok': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
            return Response({'ok': True, 'data': self.serializer_class(obj).data})
        qs = self.get_queryset(request)
        if request.query_params.get('all') == '1':
            return Response({'ok': True, 'results': self.serializer_class(qs, many=True).data, 'count': qs.count()})
        return Response(_paginate_queryset(qs, request, self.serializer_class))

    def _validate_uploaded_files(self, request):
        for upload in request.FILES.values():
            try:
                validate_image_upload(upload)
            except ImageValidationError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return None

    def post(self, request, pk=None):
        file_error = self._validate_uploaded_files(request)
        if file_error is not None:
            return file_error
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        if hasattr(self.model, 'slug') and not data.get('slug'):
            base_name = data.get('name') or data.get('title') or ''
            if base_name:
                data['slug'] = slugify(base_name)[:140]
        serializer = self.serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Created {self.module_label or self.model.__name__}: {obj}',
            action_type='created',
            target_module=self.module_label or self.module_key,
            target_ref=str(obj.pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': self.serializer_class(obj).data}, status=status.HTTP_201_CREATED)

    def _update(self, request, pk, partial=False):
        obj = self.model.objects.filter(pk=pk).first()
        if not obj:
            return Response({'ok': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        file_error = self._validate_uploaded_files(request)
        if file_error is not None:
            return file_error
        serializer = self.serializer_class(obj, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Updated {self.module_label or self.model.__name__}: {updated}',
            action_type='updated',
            target_module=self.module_label or self.module_key,
            target_ref=str(updated.pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': self.serializer_class(updated).data})

    def put(self, request, pk):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk):
        return self._update(request, pk, partial=True)

    def delete(self, request, pk):
        obj = self.model.objects.filter(pk=pk).first()
        if not obj:
            return Response({'ok': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)

        profile = request.admin_profile
        if self.require_super_admin_for_delete and profile.role != 'super_admin':
            reason = (request.data.get('reason') or request.query_params.get('reason') or '').strip()
            req_obj = ApprovalRequest.objects.create(
                requested_by_uid=profile.user_uid,
                requested_by_name=profile.full_name,
                requested_by_role=profile.role,
                action_summary=f'Delete {self.model.__name__}: {obj}',
                target_module=self.module_label or self.module_key,
                target_model=self.model.__name__,
                target_object_id=str(obj.pk),
                reason=reason or 'Requested deletion via Admin Panel.',
            )
            log_admin_action(
                profile=profile,
                action=f'Submitted deletion approval request {req_obj.request_code}',
                action_type='approval',
                target_module=self.module_label or self.module_key,
                target_ref=req_obj.request_code,
                outcome='Pending',
                ip_address=get_client_ip(request),
            )
            return Response(
                {
                    'ok': True,
                    'approval_required': True,
                    'message': 'Deletion submitted for Super Admin approval.',
                    'request': ApprovalRequestSerializer(req_obj).data,
                },
                status=status.HTTP_202_ACCEPTED,
            )

        label = str(obj)
        obj.delete()
        log_admin_action(
            profile=profile,
            action=f'Deleted {self.module_label or self.model.__name__}: {label}',
            action_type='deleted',
            target_module=self.module_label or self.module_key,
            target_ref=str(pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'deleted_id': pk})


class AdminDashboardSummaryAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'dashboard'

    def get(self, request):
        timeframe = (request.query_params.get('timeframe') or '30d').lower()
        now = timezone.now()
        days_map = {'today': 1, '7d': 7, '30d': 30, 'month': 30, 'all': 3650}
        days = days_map.get(timeframe, 30)
        since = now - timedelta(days=days)

        inquiries_qs = Inquiry.objects.filter(created_at__gte=since)
        total_inquiries = inquiries_qs.count()
        resolved_inquiries = inquiries_qs.filter(status='resolved').count()
        new_inquiries = inquiries_qs.filter(status='new').count()
        in_review_inquiries = inquiries_qs.filter(status='in_review').count()

        by_category = list(
            inquiries_qs.values('service_category__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:6]
        )

        recent_inquiries = InquiryAdminSerializer(Inquiry.objects.all()[:6], many=True).data
        profile = request.admin_profile
        can_employees = has_module_permission(profile, 'employees', 'view')
        can_interns = has_module_permission(profile, 'interns', 'view')
        can_ctrl = has_module_permission(profile, 'admin-control', 'view')
        can_users = has_module_permission(profile, 'user-roles', 'view')

        approvals = []
        audit_logs = []
        if can_ctrl:
            approvals = ApprovalRequestSerializer(
                ApprovalRequest.objects.filter(status='pending')[:6],
                many=True,
            ).data
            audit_logs = AdminAuditLogSerializer(AdminAuditLog.objects.all()[:8], many=True).data

        return Response({
            'ok': True,
            'timeframe': timeframe,
            'kpis': {
                'total_inquiries': total_inquiries,
                'new_inquiries': new_inquiries,
                'in_review_inquiries': in_review_inquiries,
                'resolved_inquiries': resolved_inquiries,
                'active_services': Service.objects.filter(is_active=True).count(),
                'active_categories': ServiceCategory.objects.filter(is_active=True).count(),
                'active_branches': Branch.objects.filter(is_active=True).count(),
                'active_notices': NoticeAnnouncement.objects.filter(is_active=True).count(),
                'active_offers': OfferPromotion.objects.filter(is_active=True).count(),
                'team_members': TeamMember.objects.filter(is_active=True).count(),
                'certificates': CertificateRecord.objects.count(),
                'employees': Employee.objects.filter(status='active').count() if can_employees else None,
                'interns': Intern.objects.filter(status='active').count() if can_interns else None,
                'pending_approvals': ApprovalRequest.objects.filter(status='pending').count() if can_ctrl else None,
                'active_users': AdminUserProfile.objects.filter(is_active=True).count() if can_users else None,
                'tracking_logs_recent': TrackingAccessLog.objects.filter(created_at__gte=since).count(),
            },
            'category_breakdown': [
                {'category': item['service_category__name'] or 'General', 'count': item['count']}
                for item in by_category
            ],
            'recent_inquiries': recent_inquiries,
            'pending_approvals': approvals,
            'recent_audit_logs': audit_logs,
        })


class AdminFileUploadAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        folder = (request.data.get('folder') or '').strip().lower()
        if not folder or folder not in UPLOAD_FOLDER_POLICY:
            return Response(
                {'ok': False, 'message': 'Invalid or missing upload folder/context.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not can_upload_to_folder(request.admin_profile, folder):
            return Response(
                {'ok': False, 'message': 'You do not have permission to upload files for this module.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        upload = request.FILES.get('file')
        if not upload:
            return Response({'ok': False, 'message': 'No file uploaded.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validated = validate_image_upload(upload)
        except ImageValidationError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            uploaded = upload_image_to_cloudinary(
                file_bytes=validated['bytes'],
                folder_key=folder,
                admin_profile=request.admin_profile,
                ext=validated['ext'],
            )
        except CloudinaryConfigError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except CloudinaryUploadError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        log_admin_action(
            profile=request.admin_profile,
            action=f'Uploaded image asset ({folder})',
            action_type='created',
            target_module='Media Upload',
            target_ref=uploaded['public_id'][:80],
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                'ok': True,
                'url': uploaded['url'],
                'public_id': uploaded['public_id'],
                'path': uploaded['public_id'],
                'folder': uploaded['asset_folder'],
                'delivery_type': uploaded['delivery_type'],
                'format': uploaded['format'],
                'width': uploaded['width'],
                'height': uploaded['height'],
            },
            status=status.HTTP_201_CREATED,
        )


class SiteConfigAdminAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'website'

    def get(self, request):
        cfg = SiteConfig.objects.filter(is_active=True).order_by('-updated_at').first()
        if not cfg:
            cfg = SiteConfig.objects.create(brand_name='UPAY SERVICES', is_active=True)
        return Response({'ok': True, 'data': SiteConfigAdminSerializer(cfg).data})

    def patch(self, request):
        cfg = SiteConfig.objects.filter(is_active=True).order_by('-updated_at').first()
        if not cfg:
            cfg = SiteConfig.objects.create(brand_name='UPAY SERVICES', is_active=True)
        ser = SiteConfigAdminSerializer(cfg, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        log_admin_action(
            profile=request.admin_profile,
            action='Updated Site Configuration',
            action_type='updated',
            target_module='Site Configuration',
            target_ref=str(cfg.pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': ser.data})


class ServiceCategoryAdminView(BaseAdminCRUDView):
    model = ServiceCategory
    serializer_class = ServiceCategoryAdminSerializer
    module_key = 'website'
    module_label = 'Service Categories'
    search_fields = ('name', 'slug', 'description')
    default_order = ('display_order', 'name')
    require_super_admin_for_delete = True


class ServiceCategoryReorderView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'website'

    def post(self, request):
        order_ids = request.data.get('ordered_ids', [])
        if not isinstance(order_ids, list):
            return Response({'ok': False, 'message': 'ordered_ids list required.'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            for idx, cid in enumerate(order_ids, start=1):
                ServiceCategory.objects.filter(pk=cid).update(display_order=idx)
        return Response({'ok': True})


class ServiceAdminView(BaseAdminCRUDView):
    model = Service
    serializer_class = ServiceAdminSerializer
    module_key = 'website'
    module_label = 'Services'
    search_fields = ('name', 'service_code', 'slug', 'short_description')
    default_order = ('display_order', 'name')
    require_super_admin_for_delete = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        cat_id = request.query_params.get('category')
        if cat_id and cat_id != 'all':
            qs = qs.filter(category_id=cat_id)
        return qs


class ServiceToggleFeaturedView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'website'

    def patch(self, request, pk):
        svc = Service.objects.filter(pk=pk).first()
        if not svc:
            return Response({'ok': False, 'message': 'Service not found.'}, status=status.HTTP_404_NOT_FOUND)
        svc.is_featured = not svc.is_featured
        svc.save(update_fields=['is_featured', 'updated_at'])
        return Response({'ok': True, 'data': ServiceAdminSerializer(svc).data})


class HeroSlideAdminView(BaseAdminCRUDView):
    model = HeroSlide
    serializer_class = HeroSlideAdminSerializer
    module_key = 'hero-faq'
    module_label = 'Hero Slider'
    search_fields = ('title', 'description')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True


class FAQAdminView(BaseAdminCRUDView):
    model = FAQ
    serializer_class = FAQAdminSerializer
    module_key = 'hero-faq'
    module_label = 'FAQs'
    search_fields = ('question', 'answer')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        scope = request.query_params.get('page_scope')
        if scope and scope != 'all':
            qs = qs.filter(page_scope=scope)
        return qs


class NoticeAdminView(BaseAdminCRUDView):
    model = NoticeAnnouncement
    serializer_class = NoticeAdminSerializer
    module_key = 'announcements'
    module_label = 'Notices & Announcements'
    search_fields = ('title', 'summary', 'label')
    default_order = ('display_order', '-publish_date')
    require_super_admin_for_delete = True


class OfferAdminView(BaseAdminCRUDView):
    model = OfferPromotion
    serializer_class = OfferAdminSerializer
    module_key = 'offers'
    module_label = 'Offers & Promotions'
    search_fields = ('title', 'description', 'promo_code')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True


class TestimonialAdminView(BaseAdminCRUDView):
    model = Testimonial
    serializer_class = TestimonialAdminSerializer
    module_key = 'testimonials'
    module_label = 'Testimonials'
    search_fields = ('customer_name', 'location', 'quote', 'service_name')
    default_order = ('display_order', '-created_at')
    require_super_admin_for_delete = True


class TeamMemberAdminView(BaseAdminCRUDView):
    model = TeamMember
    serializer_class = TeamMemberAdminSerializer
    module_key = 'leadership'
    module_label = 'Leadership & Team'
    search_fields = ('name', 'designation', 'department')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True


class GalleryItemAdminView(BaseAdminCRUDView):
    model = GalleryItem
    serializer_class = GalleryItemAdminSerializer
    module_key = 'gallery'
    module_label = 'Gallery'
    search_fields = ('title', 'caption', 'category')
    default_order = ('display_order', '-created_at')
    require_super_admin_for_delete = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        cat = request.query_params.get('category')
        if cat and cat != 'all':
            qs = qs.filter(category=cat)
        return qs


class BranchAdminView(BaseAdminCRUDView):
    model = Branch
    serializer_class = BranchAdminSerializer
    module_key = 'branches'
    module_label = 'Branches'
    search_fields = ('name', 'code', 'city', 'state', 'address_line')
    default_order = ('display_order', 'name')
    require_super_admin_for_delete = True


class RegistrationAdminView(BaseAdminCRUDView):
    model = RegistrationCertification
    serializer_class = RegistrationAdminSerializer
    module_key = 'website'
    module_label = 'Registrations & Certifications'
    search_fields = ('name', 'issuing_authority', 'registration_number')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True


class CompanyStatAdminView(BaseAdminCRUDView):
    model = CompanyStat
    serializer_class = CompanyStatAdminSerializer
    module_key = 'website'
    module_label = 'Company Statistics'
    search_fields = ('label', 'value')
    default_order = ('display_order', 'id')
    require_super_admin_for_delete = True


class LegalPolicyAdminView(BaseAdminCRUDView):
    model = LegalPolicy
    serializer_class = LegalPolicyAdminSerializer
    module_key = 'website'
    module_label = 'Legal Policies'
    search_fields = ('title', 'slug')
    default_order = ('id',)

    def _update(self, request, pk, partial=False):
        obj = self.model.objects.filter(pk=pk).first()
        if not obj:
            return Response({'ok': False, 'message': 'Policy not found.'}, status=status.HTTP_404_NOT_FOUND)
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        # Only Super Admin may set is_approved or is_published
        if request.admin_profile.role != 'super_admin':
            data.pop('is_approved', None)
            data.pop('is_published', None)
        ser = self.serializer_class(obj, data=data, partial=partial)
        ser.is_valid(raise_exception=True)
        next_body = ser.validated_data.get('body_html', obj.body_html)
        next_approved = ser.validated_data.get('is_approved', obj.is_approved)
        next_published = ser.validated_data.get('is_published', obj.is_published)
        next_effective_date = ser.validated_data.get('effective_date', obj.effective_date)
        issues = find_unresolved_legal_placeholders(next_body)
        if (next_approved or next_published) and (issues or not next_effective_date):
            missing = list(issues)
            if not next_effective_date:
                missing.append('Effective date is required before approval/publication.')
            return Response(
                {
                    'ok': False,
                    'message': 'Draft legal content with unresolved placeholders or missing effective date cannot be approved or published.',
                    'unresolved': missing,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        updated = ser.save()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Updated Legal Policy ({updated.slug})',
            action_type='updated',
            target_module='Legal Policies',
            target_ref=updated.slug,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': self.serializer_class(updated).data})


class LegalPolicyApproveView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, SuperAdminOnly]

    def post(self, request, pk):
        policy = LegalPolicy.objects.filter(pk=pk).first()
        if not policy:
            return Response({'ok': False, 'message': 'Legal policy not found.'}, status=status.HTTP_404_NOT_FOUND)
        wants_approve = bool(request.data.get('is_approved', True))
        wants_publish = bool(request.data.get('is_published', True)) and wants_approve
        if wants_approve or wants_publish:
            issues = find_unresolved_legal_placeholders(policy.body_html)
            if not policy.effective_date:
                issues.append('Effective date is required before approval/publication.')
            if issues:
                return Response(
                    {
                        'ok': False,
                        'message': 'Cannot publish draft legal policy until all placeholders, review notes, and effective date are completed.',
                        'unresolved': issues,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        policy.is_approved = wants_approve
        policy.is_published = wants_publish
        policy.save(update_fields=['is_approved', 'is_published', 'updated_at'])
        log_admin_action(
            profile=request.admin_profile,
            action=f'Legal Policy {policy.slug} approval={policy.is_approved}, published={policy.is_published}',
            action_type='approval',
            target_module='Legal Policies',
            target_ref=policy.slug,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': LegalPolicyAdminSerializer(policy).data})


class SEOMetadataAdminView(BaseAdminCRUDView):
    model = SEOMetadata
    serializer_class = SEOMetadataAdminSerializer
    module_key = 'website'
    module_label = 'Public SEO Metadata'
    search_fields = ('page_key', 'meta_title')
    default_order = ('page_key',)


class InquiryAdminView(BaseAdminCRUDView):
    model = Inquiry
    serializer_class = InquiryAdminSerializer
    module_key = 'customers'
    module_label = 'Customer Inquiries'
    search_fields = ('reference_id', 'full_name', 'mobile_number', 'email', 'service_name_snapshot')
    default_order = ('-created_at',)
    require_super_admin_for_delete = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        st = request.query_params.get('status')
        if st and st != 'all':
            qs = qs.filter(status=st)
        followup = request.query_params.get('followup')
        today = timezone.localdate()
        if followup == 'today':
            qs = qs.filter(follow_up_date=today)
        elif followup == 'upcoming':
            qs = qs.filter(follow_up_date__gt=today)
        return qs

    def _validate_uploaded_files(self, request):
        for upload in request.FILES.values():
            try:
                validate_image_upload(upload)
            except ImageValidationError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return None

    def post(self, request, pk=None):
        file_error = self._validate_uploaded_files(request)
        if file_error is not None:
            return file_error
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        if not data.get('reference_id'):
            data['reference_id'] = f'UPAY-INQ-{uuid.uuid4().hex[:8].upper()}'
        if not data.get('source'):
            data['source'] = 'admin_entry'
        ser = self.serializer_class(data=data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(reference_id=data['reference_id'])
        log_admin_action(
            profile=request.admin_profile,
            action=f'Added Inquiry {obj.reference_id}',
            action_type='created',
            target_module='Customer Management',
            target_ref=obj.reference_id,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': self.serializer_class(obj).data}, status=status.HTTP_201_CREATED)


class InquiryExportCSVView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'customers'
    action_map = {'GET': 'export'}

    def get(self, request):
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="upay_inquiries.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Reference ID', 'Full Name', 'Mobile', 'Email', 'Service', 'Source', 'Assigned Staff', 'Follow-up Date', 'Status', 'Created At'])
        for inq in Inquiry.objects.all().order_by('-created_at'):
            writer.writerow([
                inq.reference_id, inq.full_name, inq.mobile_number, inq.email,
                inq.service_name_snapshot, inq.source, inq.assigned_staff_name,
                inq.follow_up_date or '', inq.status, inq.created_at.isoformat(),
            ])
        return resp


class InternAdminView(BaseAdminCRUDView):
    model = Intern
    serializer_class = InternAdminSerializer
    module_key = 'interns'
    module_label = 'Intern Management'
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    require_super_admin_for_delete = True
    search_fields = ('intern_code', 'full_name', 'internship_role', 'college_course', 'mentor_name', 'email', 'phone')
    default_order = ('-created_at',)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('documents')


class EmployeeAdminView(BaseAdminCRUDView):
    model = Employee
    serializer_class = EmployeeAdminSerializer
    module_key = 'employees'
    module_label = 'Employee Management'
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    require_super_admin_for_delete = True
    search_fields = ('employee_code', 'full_name', 'designation', 'department', 'email', 'phone')
    default_order = ('-created_at',)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('documents')


class CandidateDocumentListCreateView(APIView):
    """Upload & list private personal documents for Interns and Employees per module RBAC."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        owner_type = (request.query_params.get('owner_type') or '').strip().lower()
        owner_id = request.query_params.get('owner_id')
        if owner_type not in ('intern', 'employee') or not owner_id:
            return Response({'ok': False, 'message': 'owner_type and owner_id are required.'}, status=status.HTTP_400_BAD_REQUEST)
        mod_key = 'interns' if owner_type == 'intern' else 'employees'
        if not has_module_permission(request.admin_profile, mod_key, 'view'):
            return Response({'ok': False, 'message': 'You do not have permission to view these documents.'}, status=status.HTTP_403_FORBIDDEN)
        if owner_type == 'intern':
            qs = CandidateDocument.objects.filter(owner_type='intern', intern_id=owner_id)
        else:
            qs = CandidateDocument.objects.filter(owner_type='employee', employee_id=owner_id)
        return Response({'ok': True, 'results': CandidateDocumentSerializer(qs, many=True).data})

    def post(self, request):
        owner_type = (request.data.get('owner_type') or '').strip().lower()
        owner_id = request.data.get('owner_id')
        doc_type = (request.data.get('document_type') or '').strip().lower()
        custom_label = (request.data.get('custom_label') or '').strip()

        if owner_type not in ('intern', 'employee') or not owner_id:
            return Response({'ok': False, 'message': 'Valid owner_type and owner_id are required.'}, status=status.HTTP_400_BAD_REQUEST)
        mod_key = 'interns' if owner_type == 'intern' else 'employees'
        if not (has_module_permission(request.admin_profile, mod_key, 'add') or has_module_permission(request.admin_profile, mod_key, 'edit')):
            return Response({'ok': False, 'message': 'You do not have permission to upload documents for this module.'}, status=status.HTTP_403_FORBIDDEN)

        valid_doc_types = {choice[0] for choice in CandidateDocument.DOCUMENT_TYPE_CHOICES}
        if doc_type not in valid_doc_types:
            return Response({'ok': False, 'message': 'Invalid document type selected.'}, status=status.HTTP_400_BAD_REQUEST)
        if doc_type == 'other' and not custom_label:
            return Response({'ok': False, 'message': 'Please provide a document name/label for "Other".'}, status=status.HTTP_400_BAD_REQUEST)

        intern_obj = None
        emp_obj = None
        if owner_type == 'intern':
            intern_obj = Intern.objects.filter(pk=owner_id).first()
            if not intern_obj:
                return Response({'ok': False, 'message': 'Intern record not found.'}, status=status.HTTP_404_NOT_FOUND)
            owner_code = intern_obj.intern_code or f'intern-{intern_obj.id}'
        else:
            emp_obj = Employee.objects.filter(pk=owner_id).first()
            if not emp_obj:
                return Response({'ok': False, 'message': 'Employee record not found.'}, status=status.HTTP_404_NOT_FOUND)
            owner_code = emp_obj.employee_code or f'emp-{emp_obj.id}'

        upload = request.FILES.get('file')
        if not upload:
            return Response({'ok': False, 'message': 'No document file uploaded.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validated = validate_candidate_document_upload(upload)
        except ImageValidationError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            uploaded = upload_candidate_document_to_cloudinary(
                file_bytes=validated['bytes'],
                owner_type=owner_type,
                owner_code=owner_code,
                ext=validated['ext'],
                resource_type=validated['resource_type'],
            )
        except CloudinaryConfigError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except CloudinaryUploadError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        doc = CandidateDocument.objects.create(
            owner_type=owner_type,
            intern=intern_obj,
            employee=emp_obj,
            document_type=doc_type,
            custom_label=custom_label if doc_type == 'other' else '',
            cloudinary_public_id=uploaded['public_id'],
            resource_type=uploaded['resource_type'],
            delivery_type='authenticated',
            file_format=uploaded['format'],
            file_size_bytes=validated['file_size'],
            original_filename=(upload.name or '')[:255],
            uploaded_by_uid=request.admin_profile.user_uid,
        )

        log_admin_action(
            profile=request.admin_profile,
            action=f'Uploaded private {doc.display_label} document for {owner_code}',
            action_type='created',
            target_module='Candidate Documents',
            target_ref=owner_code,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': CandidateDocumentSerializer(doc).data}, status=status.HTTP_201_CREATED)


class CandidateDocumentDetailView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]

    def delete(self, request, pk: int):
        doc = CandidateDocument.objects.filter(pk=pk).first()
        if not doc:
            return Response({'ok': False, 'message': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)
        mod_key = 'interns' if doc.owner_type == 'intern' else 'employees'
        if not has_module_permission(request.admin_profile, mod_key, 'manage'):
            return Response({'ok': False, 'message': 'You do not have permission to delete this document.'}, status=status.HTTP_403_FORBIDDEN)
        label = doc.display_label
        doc.delete()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Deleted candidate document #{pk} ({label})',
            action_type='deleted',
            target_module='Candidate Documents',
            target_ref=str(pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True})


class CandidateDocumentDownloadView(APIView):
    """Stream authenticated Cloudinary candidate documents exclusively to authorized users."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin]

    def get(self, request, pk: int):
        doc = CandidateDocument.objects.filter(pk=pk).first()
        if not doc:
            return Response({'ok': False, 'message': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)
        mod_key = 'interns' if doc.owner_type == 'intern' else 'employees'
        if not has_module_permission(request.admin_profile, mod_key, 'view'):
            return Response({'ok': False, 'message': 'You do not have permission to access this document.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            signed_url = sign_candidate_document_download_url(doc)
        except CloudinaryConfigError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        try:
            upstream = requests.get(signed_url, timeout=15)
            if upstream.status_code != 200:
                return Response({'ok': False, 'message': 'Unable to retrieve document from storage.'}, status=status.HTTP_502_BAD_GATEWAY)
        except requests.RequestException:
            return Response({'ok': False, 'message': 'Document storage service unavailable.'}, status=status.HTTP_502_BAD_GATEWAY)

        fmt = (doc.file_format or '').lower()
        mime_map = {
            'pdf': 'application/pdf',
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'webp': 'image/webp',
        }
        content_type = mime_map.get(fmt, 'application/octet-stream')
        safe_name = doc.original_filename or f'document-{doc.id}.{fmt or "bin"}'
        disposition = 'attachment' if request.query_params.get('download') == '1' else 'inline'
        resp = HttpResponse(upstream.content, content_type=content_type)
        resp['Content-Disposition'] = f'{disposition}; filename="{safe_name}"'
        resp['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
        resp['Pragma'] = 'no-cache'
        resp['X-Content-Type-Options'] = 'nosniff'
        return resp


class CertificateAdminView(BaseAdminCRUDView):
    model = CertificateRecord
    serializer_class = CertificateAdminSerializer
    module_key = 'certificates'
    module_label = 'Certificate Management'
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    require_super_admin_for_delete = True
    search_fields = ('certificate_number', 'recipient_name', 'certificate_type', 'role_or_designation', 'candidate_code_snapshot')
    default_order = ('-issue_date', '-id')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        cat = request.query_params.get('category')
        if cat and cat != 'all':
            qs = qs.filter(category=cat)
        return qs

    def post(self, request, pk=None):
        return Response(
            {
                'ok': False,
                'message': 'Certificates must be issued from an existing Intern or Employee record via /api/admin/certificates/issue/.',
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    def _update(self, request, pk, partial=False):
        return Response(
            {
                'ok': False,
                'message': 'Issued certificate details are immutable. Use revoke/visibility actions instead.',
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class CertificateIssueAPIView(APIView):
    """Issue a certificate strictly from an existing Intern or Employee record with server-enforced rules."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'certificates'
    action_map = {'POST': 'add'}

    @transaction.atomic
    def post(self, request):
        source_type = (request.data.get('source_type') or '').strip().lower()
        source_id = request.data.get('source_id')
        remarks = (request.data.get('remarks') or '').strip()
        is_public = bool(request.data.get('is_public_verifiable', True))

        if source_type not in ('intern', 'employee') or not source_id:
            return Response(
                {'ok': False, 'message': 'Please select an existing Intern or Employee record.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        today = timezone.localdate()
        yy = today.year % 100

        if source_type == 'intern':
            intern = Intern.objects.filter(pk=source_id).first()
            if not intern:
                return Response({'ok': False, 'message': 'Selected Intern record was not found.'}, status=status.HTTP_404_NOT_FOUND)

            if not intern.end_date:
                return Response(
                    {
                        'ok': False,
                        'message': 'Internship certificate cannot be issued until the intern\'s completion/end date is entered.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if intern.end_date > today:
                return Response(
                    {
                        'ok': False,
                        'message': 'Internship certificate cannot be issued yet because the internship completion/end date is in the future.',
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            category = 'intern'
            prefix = 'UPAY-INT'
            serial = AnnualSequenceCounter.next_serial(
                scope='cert_intern',
                year=today.year,
                existing_codes=CertificateRecord.objects.filter(
                    certificate_number__regex=rf'^{prefix}-{yy:02d}\d+$'
                ).values_list('certificate_number', flat=True),
                suffix_start=len(f'{prefix}-{yy:02d}'),
            )
            cert_number = f'{prefix}-{yy:02d}{serial:03d}'
            cert = CertificateRecord.objects.create(
                certificate_number=cert_number,
                recipient_name=intern.full_name,
                certificate_type=(request.data.get('certificate_type') or '').strip() or 'Internship Certificate',
                category=category,
                source_type='intern',
                source_intern=intern,
                candidate_code_snapshot=intern.intern_code,
                role_or_designation=intern.internship_role,
                department=intern.college_course,
                mentor_name=intern.mentor_name,
                start_date=intern.start_date,
                completion_date=intern.end_date,
                remarks=remarks,
                issuing_organization='UPAY SERVICES',
                issue_date=today,
                issued_by_uid=request.admin_profile.user_uid,
                issued_by_name=request.admin_profile.full_name,
                status='valid',
                is_public_verifiable=is_public,
            )
        else:
            employee = Employee.objects.filter(pk=source_id).first()
            if not employee:
                return Response({'ok': False, 'message': 'Selected Employee record was not found.'}, status=status.HTTP_404_NOT_FOUND)

            req_cat = (request.data.get('category') or 'employee').strip().lower()
            category = req_cat if req_cat in ('employee', 'experience') else 'employee'
            prefix = 'UPAY-EXP' if category == 'experience' else 'UPAY-EMP'
            default_title = 'Experience Certificate' if category == 'experience' else 'Employee Certificate'
            serial = AnnualSequenceCounter.next_serial(
                scope=f'cert_{category}',
                year=today.year,
                existing_codes=CertificateRecord.objects.filter(
                    certificate_number__regex=rf'^{prefix}-{yy:02d}\d+$'
                ).values_list('certificate_number', flat=True),
                suffix_start=len(f'{prefix}-{yy:02d}'),
            )
            cert_number = f'{prefix}-{yy:02d}{serial:03d}'
            cert = CertificateRecord.objects.create(
                certificate_number=cert_number,
                recipient_name=employee.full_name,
                certificate_type=(request.data.get('certificate_type') or '').strip() or default_title,
                category=category,
                source_type='employee',
                source_employee=employee,
                candidate_code_snapshot=employee.employee_code,
                role_or_designation=employee.designation,
                department=employee.department,
                mentor_name='',
                start_date=employee.joining_date,
                completion_date=None,
                remarks=remarks,
                issuing_organization='UPAY SERVICES',
                issue_date=today,
                issued_by_uid=request.admin_profile.user_uid,
                issued_by_name=request.admin_profile.full_name,
                status='valid',
                is_public_verifiable=is_public,
            )

        log_admin_action(
            profile=request.admin_profile,
            action=f'Issued certificate {cert.certificate_number} for {cert.recipient_name}',
            action_type='created',
            target_module='Certificate Management',
            target_ref=cert.certificate_number,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': CertificateAdminSerializer(cert).data}, status=status.HTTP_201_CREATED)


class CertificateRevokeAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'certificates'
    action_map = {'POST': 'manage'}

    def post(self, request, pk: int):
        cert = CertificateRecord.objects.filter(pk=pk).first()
        if not cert:
            return Response({'ok': False, 'message': 'Certificate record not found.'}, status=status.HTTP_404_NOT_FOUND)
        cert.status = 'revoked'
        cert.revoked_at = timezone.now()
        cert.revocation_reason = (request.data.get('reason') or '').strip()[:255]
        cert.save(update_fields=['status', 'revoked_at', 'revocation_reason', 'updated_at'])
        log_admin_action(
            profile=request.admin_profile,
            action=f'Revoked certificate {cert.certificate_number}',
            action_type='security',
            target_module='Certificate Management',
            target_ref=cert.certificate_number,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': CertificateAdminSerializer(cert).data})


class AdminCertificatePreviewAPIView(APIView):
    """On-demand SVG certificate preview using the current template (no file/DB/Cloudinary writes)."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'certificates'
    renderer_classes = [SVGRenderer, JSONRenderer]

    def get(self, request, pk: int):
        record = CertificateRecord.objects.filter(pk=pk).first()
        if not record:
            return Response({'ok': False, 'message': 'Certificate record not found.'}, status=status.HTTP_404_NOT_FOUND)
        svg_markup = render_certificate_svg(record, base_url=public_base_url(request))
        return _svg_no_cache_response(svg_markup)


class CandidateLetterAdminView(APIView):
    """Manage saved Experience & Internship Letter text linked to candidate snapshots (no PDFs stored)."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'certificates'

    def get(self, request, pk: int = None):
        if pk is not None:
            letter = CandidateLetter.objects.filter(pk=pk).first()
            if not letter:
                return Response({'ok': False, 'message': 'Letter not found.'}, status=status.HTTP_404_NOT_FOUND)
            return Response({'ok': True, 'data': CandidateLetterSerializer(letter).data})

        qs = CandidateLetter.objects.all()
        ltype = (request.query_params.get('letter_type') or '').strip().lower()
        if ltype and ltype != 'all':
            qs = qs.filter(letter_type=ltype)
        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(recipient_name__icontains=q)
                | Q(candidate_code_snapshot__icontains=q)
                | Q(subject__icontains=q)
            )
        return Response(_paginate_queryset(qs, request, CandidateLetterSerializer))

    def post(self, request):
        source_type = (request.data.get('source_type') or '').strip().lower()
        source_id = request.data.get('source_id')
        letter_type = (request.data.get('letter_type') or '').strip().lower()
        if source_type not in ('intern', 'employee') or not source_id:
            return Response({'ok': False, 'message': 'Please select an existing Intern or Employee record.'}, status=status.HTTP_400_BAD_REQUEST)
        if letter_type not in ('experience', 'internship'):
            return Response({'ok': False, 'message': 'letter_type must be "experience" or "internship".'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            clean_html = sanitize_letter_html(request.data.get('body_html', ''))
        except UnsafeLetterContentError as exc:
            return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        intern_obj = None
        emp_obj = None
        if source_type == 'intern':
            intern_obj = Intern.objects.filter(pk=source_id).first()
            if not intern_obj:
                return Response({'ok': False, 'message': 'Intern record not found.'}, status=status.HTTP_404_NOT_FOUND)
            snap = {
                'candidate_code_snapshot': intern_obj.intern_code,
                'recipient_name': intern_obj.full_name,
                'role_or_designation': intern_obj.internship_role,
                'department': intern_obj.college_course,
                'start_date': intern_obj.start_date,
                'end_date': intern_obj.end_date,
                'mentor_name': intern_obj.mentor_name,
            }
        else:
            emp_obj = Employee.objects.filter(pk=source_id).first()
            if not emp_obj:
                return Response({'ok': False, 'message': 'Employee record not found.'}, status=status.HTTP_404_NOT_FOUND)
            snap = {
                'candidate_code_snapshot': emp_obj.employee_code,
                'recipient_name': emp_obj.full_name,
                'role_or_designation': emp_obj.designation,
                'department': emp_obj.department,
                'start_date': emp_obj.joining_date,
                'end_date': None,
                'mentor_name': '',
            }

        letter = CandidateLetter.objects.create(
            letter_type=letter_type,
            source_type=source_type,
            source_intern=intern_obj,
            source_employee=emp_obj,
            subject=(request.data.get('subject') or '').strip()[:220] or f'{letter_type.title()} Letter — {snap["recipient_name"]}',
            letter_date=timezone.localdate(),
            body_html=clean_html,
            created_by_uid=request.admin_profile.user_uid,
            **snap,
        )
        log_admin_action(
            profile=request.admin_profile,
            action=f'Saved {letter_type} letter for {letter.recipient_name} ({letter.candidate_code_snapshot})',
            action_type='created',
            target_module='Candidate Letters',
            target_ref=str(letter.id),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': CandidateLetterSerializer(letter).data}, status=status.HTTP_201_CREATED)

    def patch(self, request, pk: int):
        letter = CandidateLetter.objects.filter(pk=pk).first()
        if not letter:
            return Response({'ok': False, 'message': 'Letter not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'body_html' in request.data:
            try:
                letter.body_html = sanitize_letter_html(request.data.get('body_html', ''))
            except UnsafeLetterContentError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        if 'subject' in request.data:
            letter.subject = (request.data.get('subject') or '').strip()[:220]
        if 'letter_type' in request.data and request.data.get('letter_type') in ('experience', 'internship'):
            letter.letter_type = request.data.get('letter_type')

        letter.save()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Updated letter #{letter.id} for {letter.recipient_name}',
            action_type='updated',
            target_module='Candidate Letters',
            target_ref=str(letter.id),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': CandidateLetterSerializer(letter).data})

    def delete(self, request, pk: int):
        letter = CandidateLetter.objects.filter(pk=pk).first()
        if not letter:
            return Response({'ok': False, 'message': 'Letter not found.'}, status=status.HTTP_404_NOT_FOUND)
        letter.delete()
        log_admin_action(
            profile=request.admin_profile,
            action=f'Deleted letter #{pk}',
            action_type='deleted',
            target_module='Candidate Letters',
            target_ref=str(pk),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True})


class AdminLetterheadSVGView(APIView):
    """Serve the official letterhead SVG (public_website/assets/letter_head.svg) to certificate-authorized admins."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'certificates'
    renderer_classes = [SVGRenderer, JSONRenderer]

    def get(self, request):
        svg_path = Path(settings.BASE_DIR) / 'assets' / 'letter_head.svg'
        if not svg_path.exists():
            return Response({'ok': False, 'message': 'Letterhead asset missing.'}, status=status.HTTP_404_NOT_FOUND)
        return _svg_no_cache_response(svg_path.read_text(encoding='utf-8'))


class AdminUserManagementView(BaseAdminCRUDView):
    model = AdminUserProfile
    serializer_class = AdminUserProfileSerializer
    module_key = 'user-roles'
    module_label = 'User & Access Management'
    search_fields = ('user_code', 'full_name', 'email', 'mobile_number')
    default_order = ('id',)

    def _validate_uploaded_files(self, request):
        for upload in request.FILES.values():
            try:
                validate_image_upload(upload)
            except ImageValidationError as exc:
                return Response({'ok': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return None

    def post(self, request, pk=None):
        profile = request.admin_profile
        if profile.role != 'super_admin':
            return Response(
                {'ok': False, 'message': 'Only Super Admin can create Firebase and Admin Panel user accounts.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        file_error = self._validate_uploaded_files(request)
        if file_error is not None:
            return file_error

        raw = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)

        def _pop_str(key):
            val = raw.pop(key, '')
            if isinstance(val, list):
                val = val[0] if val else ''
            return val if isinstance(val, str) else str(val or '')

        password = _pop_str('password')
        confirm_password = _pop_str('confirm_password')
        raw.pop('user_uid', None)

        email = (raw.get('email') or '').strip().lower()
        raw['email'] = email
        try:
            validate_email(email)
        except DjangoValidationError:
            return Response({'ok': False, 'message': 'Please enter a valid email address.'}, status=status.HTTP_400_BAD_REQUEST)

        if not password or not confirm_password:
            return Response(
                {'ok': False, 'message': 'Initial password and confirm password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if password != confirm_password:
            return Response(
                {'ok': False, 'message': 'Initial password and confirm password do not match.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(password) < 8 or not password.strip() or not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            return Response(
                {'ok': False, 'message': 'Initial password must be at least 8 characters long and include both letters and numbers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if AdminUserProfile.objects.filter(email__iexact=email).exists():
            return Response(
                {'ok': False, 'code': 'duplicate_profile_email', 'message': 'An Admin Panel user profile with this email already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Sanitize per-user permission overrides cleanly before provisioning
        if 'module_permissions' in raw:
            raw['module_permissions'] = sanitize_module_permissions(raw.get('module_permissions'))

        # Validate non-UID profile fields cleanly before provisioning in Firebase
        precheck_data = raw.copy() if hasattr(raw, 'copy') else dict(raw)
        precheck_data['user_uid'] = f'precheck:{uuid.uuid4().hex}'
        pre_ser = self.serializer_class(data=precheck_data)
        pre_ser.is_valid(raise_exception=True)

        full_name = pre_ser.validated_data.get('full_name', '')
        is_active = bool(pre_ser.validated_data.get('is_active', True))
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
            if AdminUserProfile.objects.filter(user_uid=created_uid).exists():
                raise IntegrityError('A profile with this Firebase UID already exists.')
            final_data = raw.copy() if hasattr(raw, 'copy') else dict(raw)
            final_data['email'] = fb_user['email']
            final_data['user_uid'] = created_uid
            final_ser = self.serializer_class(data=final_data)
            final_ser.is_valid(raise_exception=True)
            obj = final_ser.save()
        except Exception:
            try:
                delete_firebase_user(created_uid)
            except Exception:
                pass
            return Response(
                {
                    'ok': False,
                    'message': 'Could not save Admin Panel user profile. The newly created Firebase account was rolled back.',
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        log_admin_action(
            profile=profile,
            action=f'Created Firebase & Admin user {obj.full_name} ({obj.role})',
            action_type='created',
            target_module='User & Access Roles',
            target_ref=obj.user_code,
            ip_address=get_client_ip(request),
        )
        if obj.module_permissions:
            log_admin_action(
                profile=profile,
                action=f'Set initial permissions for {obj.user_code}: {", ".join(f"{k}={v}" for k, v in obj.module_permissions.items())}',
                action_type='security',
                target_module='User & Access Roles',
                target_ref=obj.user_code,
                ip_address=get_client_ip(request),
            )
        return Response({'ok': True, 'data': self.serializer_class(obj).data}, status=status.HTTP_201_CREATED)

    def _update(self, request, pk, partial=False):
        if request.admin_profile.role != 'super_admin':
            return Response(
                {'ok': False, 'message': 'Only Super Admin can modify user roles or account status.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        obj = AdminUserProfile.objects.filter(pk=pk).first()
        if not obj:
            return Response({'ok': False, 'message': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)
        old_role = obj.role
        before_effective = get_effective_permissions(obj)

        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        data.pop('password', None)
        data.pop('confirm_password', None)
        if obj.user_uid and not obj.user_uid.startswith('pending:'):
            data.pop('user_uid', None)
        if 'module_permissions' in data:
            data['module_permissions'] = sanitize_module_permissions(data.get('module_permissions'))

        ser = self.serializer_class(obj, data=data, partial=partial)
        ser.is_valid(raise_exception=True)
        updated = ser.save()
        if not updated.is_active:
            TrustedDevice.objects.filter(user_uid=updated.user_uid).update(is_active=False)
            LoginSession.objects.filter(user_uid=updated.user_uid).update(is_active=False)

        after_effective = get_effective_permissions(updated)
        perm_diffs = summarize_permission_changes(before_effective, after_effective)

        log_admin_action(
            profile=request.admin_profile,
            action=f'Updated user {updated.user_code} (role={updated.role}, active={updated.is_active})',
            action_type='updated',
            target_module='User & Access Roles',
            target_ref=updated.user_code,
            ip_address=get_client_ip(request),
        )
        if old_role != updated.role or perm_diffs:
            diff_summary = '; '.join(perm_diffs) if perm_diffs else f'role changed {old_role} -> {updated.role}'
            log_admin_action(
                profile=request.admin_profile,
                action=f'Permissions updated for {updated.full_name} ({updated.user_code}): {diff_summary}'[:250],
                action_type='security',
                target_module='User & Access Roles',
                target_ref=updated.user_code,
                ip_address=get_client_ip(request),
            )
        return Response({'ok': True, 'data': self.serializer_class(updated).data})

    def delete(self, request, pk):
        return Response(
            {'ok': False, 'message': 'Deactivate user accounts instead of deleting them to preserve audit history.'},
            status=status.HTTP_400_BAD_REQUEST,
        )


class PermissionChangeRequestView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'user-roles'

    def get(self, request):
        qs = PermissionChangeRequest.objects.all()
        return Response({'ok': True, 'results': PermissionChangeRequestSerializer(qs, many=True).data})

    def post(self, request):
        ser = PermissionChangeRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(
            requested_by_uid=request.admin_profile.user_uid,
            requested_by_name=request.admin_profile.full_name,
        )
        log_admin_action(
            profile=request.admin_profile,
            action=f'Submitted permission change request {obj.request_code}',
            action_type='approval',
            target_module='User & Access Roles',
            target_ref=obj.request_code,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': PermissionChangeRequestSerializer(obj).data}, status=status.HTTP_201_CREATED)


class PermissionChangeDecisionView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, SuperAdminOnly]

    def post(self, request, pk, decision):
        req_obj = PermissionChangeRequest.objects.filter(pk=pk).first()
        if not req_obj or req_obj.status != 'pending':
            return Response({'ok': False, 'message': 'Pending request not found.'}, status=status.HTTP_404_NOT_FOUND)
        if decision not in ('approve', 'reject'):
            return Response({'ok': False, 'message': 'Invalid decision.'}, status=status.HTTP_400_BAD_REQUEST)

        req_obj.status = 'approved' if decision == 'approve' else 'rejected'
        req_obj.reviewed_by_uid = request.admin_profile.user_uid
        req_obj.reviewed_by_name = request.admin_profile.full_name
        req_obj.reviewed_at = timezone.now()
        req_obj.save()

        if decision == 'approve' and req_obj.proposed_permissions:
            target = AdminUserProfile.objects.filter(user_uid=req_obj.target_user_uid).first()
            if target and target.role != 'super_admin':
                before_eff = get_effective_permissions(target)
                target.module_permissions = sanitize_module_permissions(req_obj.proposed_permissions)
                target.save(update_fields=['module_permissions', 'updated_at'])
                after_eff = get_effective_permissions(target)
                diffs = summarize_permission_changes(before_eff, after_eff)
                if diffs:
                    log_admin_action(
                        profile=request.admin_profile,
                        action=f'Applied approved permissions for {target.user_code}: {"; ".join(diffs)}'[:250],
                        action_type='security',
                        target_module='User & Access Roles',
                        target_ref=target.user_code,
                        ip_address=get_client_ip(request),
                    )

        log_admin_action(
            profile=request.admin_profile,
            action=f'{req_obj.status.title()} permission request {req_obj.request_code}',
            action_type='approval',
            target_module='User & Access Roles',
            target_ref=req_obj.request_code,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': PermissionChangeRequestSerializer(req_obj).data})


class ApprovalRequestListView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'admin-control'

    def get(self, request):
        qs = ApprovalRequest.objects.all()
        st = request.query_params.get('status')
        if st and st != 'all':
            qs = qs.filter(status=st)
        return Response(_paginate_queryset(qs, request, ApprovalRequestSerializer))


class ApprovalRequestDecisionView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, SuperAdminOnly]

    MODEL_MAP = {
        'HeroSlide': HeroSlide,
        'Service': Service,
        'ServiceCategory': ServiceCategory,
        'NoticeAnnouncement': NoticeAnnouncement,
        'OfferPromotion': OfferPromotion,
        'Testimonial': Testimonial,
        'TeamMember': TeamMember,
        'GalleryItem': GalleryItem,
        'Branch': Branch,
        'FAQ': FAQ,
        'Inquiry': Inquiry,
        'RegistrationCertification': RegistrationCertification,
        'CompanyStat': CompanyStat,
    }

    @transaction.atomic
    def post(self, request, pk, decision):
        req_obj = ApprovalRequest.objects.select_for_update().filter(pk=pk).first()
        if not req_obj or req_obj.status != 'pending':
            return Response({'ok': False, 'message': 'Pending approval request not found.'}, status=status.HTTP_404_NOT_FOUND)
        if decision not in ('approve', 'reject'):
            return Response({'ok': False, 'message': 'Invalid decision.'}, status=status.HTTP_400_BAD_REQUEST)

        req_obj.status = 'approved' if decision == 'approve' else 'rejected'
        req_obj.reviewed_by_uid = request.admin_profile.user_uid
        req_obj.reviewed_by_name = request.admin_profile.full_name
        req_obj.reviewed_at = timezone.now()
        req_obj.review_notes = (request.data.get('review_notes') or '').strip()
        req_obj.save()

        if decision == 'approve':
            model_cls = self.MODEL_MAP.get(req_obj.target_model)
            if model_cls and req_obj.target_object_id:
                model_cls.objects.filter(pk=req_obj.target_object_id).delete()

        log_admin_action(
            profile=request.admin_profile,
            action=f'{req_obj.status.title()} request {req_obj.request_code}: {req_obj.action_summary}',
            action_type='approval',
            target_module='Administrative Control',
            target_ref=req_obj.request_code,
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True, 'data': ApprovalRequestSerializer(req_obj).data})


class AdminAuditLogListView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'admin-control'


    def get(self, request):
        qs = AdminAuditLog.objects.all()
        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(Q(actor_name__icontains=q) | Q(action__icontains=q) | Q(target_module__icontains=q))
        mod = request.query_params.get('module')
        if mod and mod != 'all':
            qs = qs.filter(target_module__icontains=mod)
        return Response(_paginate_queryset(qs, request, AdminAuditLogSerializer))


class TrackingReadOnlyApplicationsView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'admin-control'

    def get(self, request):
        q = request.query_params.get('q', '')
        limit = request.query_params.get('limit', 20)
        service_id = request.query_params.get('service_id', '')
        page = request.query_params.get('page', 1)
        kwargs = {'query': q, 'limit': limit}
        if service_id:
            kwargs['service_id'] = service_id
        if page not in ('', 1, '1', None):
            kwargs['page'] = page
        result = fetch_tracking_applications(**kwargs)
        http_status = status.HTTP_200_OK if result.get('available') or not result.get('configured') else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response({'ok': result.get('available', False), **result}, status=http_status)


class TrackingLockoutAdminView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'admin-control'

    def get(self, request):
        now = timezone.now()
        active_locks = list(
            TrackingAttemptState.objects.filter(locked_until__gt=now).values(
                'id', 'identifier_type', 'failed_attempts', 'lockout_tier', 'locked_until', 'last_attempt_at'
            )
        )
        recent_logs = list(
            TrackingAccessLog.objects.all().order_by('-created_at')[:30].values(
                'id', 'application_number_masked', 'outcome', 'flow', 'client_ip', 'created_at'
            )
        )
        return Response({'ok': True, 'active_lockouts': active_locks, 'recent_logs': recent_logs})

    def post(self, request):
        lock_id = request.data.get('lockout_id')
        if not lock_id:
            return Response({'ok': False, 'message': 'lockout_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        deleted, _ = TrackingAttemptState.objects.filter(pk=lock_id).delete()
        if not deleted:
            return Response({'ok': False, 'message': 'Lockout record not found.'}, status=status.HTTP_404_NOT_FOUND)
        log_admin_action(
            profile=request.admin_profile,
            action=f'Reset tracking lockout #{lock_id}',
            action_type='security',
            target_module='Administrative Control',
            target_ref=str(lock_id),
            ip_address=get_client_ip(request),
        )
        return Response({'ok': True})


class AdminToolsUserView(APIView):
    """Proxy Tools user management securely to the standalone tools/ service."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    module_key = 'tools-users'

    def _upstream_path(self, pk=None):
        return f'/internal/api/users/{pk}/' if pk is not None else '/internal/api/users/'

    def get(self, request, pk=None):
        resp, _ = proxy_tools_request(request, self._upstream_path(pk))
        return resp

    def post(self, request, pk=None):
        mode = str(request.data.get('provisioning_mode') or 'create').strip().lower()
        resp, payload = proxy_tools_request(request, '/internal/api/users/')
        if resp.status_code in (200, 201) and isinstance(payload, dict) and payload.get('ok'):
            data = payload.get('data') or {}
            action_prefix = 'Linked existing Firebase account to Tools user' if mode == 'link' else 'Created Firebase & Tools user'
            log_admin_action(
                profile=request.admin_profile,
                action=f'{action_prefix} {data.get("full_name", "")} ({data.get("user_code", "")})',
                action_type='created',
                target_module='Tools Users',
                target_ref=str(data.get('user_code') or pk or ''),
                ip_address=get_client_ip(request),
            )
        return resp

    def patch(self, request, pk):
        resp, payload = proxy_tools_request(request, self._upstream_path(pk))
        if resp.status_code == 200 and isinstance(payload, dict) and payload.get('ok'):
            data = payload.get('data') or {}
            is_active = bool(data.get('is_active', True))
            log_admin_action(
                profile=request.admin_profile,
                action=f'Updated Tools user {data.get("user_code", pk)} (active={is_active})',
                action_type='updated' if is_active else 'security',
                target_module='Tools Users',
                target_ref=str(data.get('user_code') or pk),
                ip_address=get_client_ip(request),
            )
        return resp

    def put(self, request, pk):
        return self.patch(request, pk)

    def delete(self, request, pk):
        resp, _ = proxy_tools_request(request, self._upstream_path(pk))
        return resp


class AdminPortalToolView(APIView):
    """Proxy tool publishing, updates, and deactivation to the standalone tools/ service."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, ModuleRBACPermission]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    module_key = 'tools'

    def _upstream_path(self, pk=None):
        return f'/internal/api/tools/{pk}/' if pk is not None else '/internal/api/tools/'

    def get(self, request, pk=None):
        resp, _ = proxy_tools_request(request, self._upstream_path(pk))
        return resp

    def post(self, request, pk=None):
        resp, payload = proxy_tools_request(request, '/internal/api/tools/')
        if resp.status_code in (200, 201) and isinstance(payload, dict) and payload.get('ok'):
            data = payload.get('data') or {}
            log_admin_action(
                profile=request.admin_profile,
                action=f'Published tool "{data.get("name", "")}" ({data.get("slug", "")})',
                action_type='created',
                target_module='Tools Portal',
                target_ref=str(data.get('slug') or ''),
                ip_address=get_client_ip(request),
            )
        return resp

    def patch(self, request, pk):
        resp, payload = proxy_tools_request(request, self._upstream_path(pk))
        if resp.status_code == 200 and isinstance(payload, dict) and payload.get('ok'):
            data = payload.get('data') or {}
            is_active = bool(data.get('is_active', True))
            log_admin_action(
                profile=request.admin_profile,
                action=f'Updated tool "{data.get("name", "")}" ({data.get("slug", pk)})',
                action_type='updated' if is_active else 'security',
                target_module='Tools Portal',
                target_ref=str(data.get('slug') or pk),
                ip_address=get_client_ip(request),
            )
        return resp

    def put(self, request, pk):
        return self.patch(request, pk)

    def delete(self, request, pk):
        if request.admin_profile.role != 'super_admin':
            return Response(
                {'ok': False, 'message': 'Only Super Admin can delete tools permanently. Admins may deactivate tools via Edit.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        resp, _ = proxy_tools_request(request, self._upstream_path(pk))
        if resp.status_code == 200:
            log_admin_action(
                profile=request.admin_profile,
                action=f'Deleted tool #{pk}',
                action_type='deleted',
                target_module='Tools Portal',
                target_ref=str(pk),
                ip_address=get_client_ip(request),
            )
        return resp


class AdminToolsAccessLogView(APIView):
    """Proxy standalone Tools security & usage audit logs (Super Admin only)."""

    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAuthenticatedAdmin, SuperAdminOnly]

    def get(self, request):
        resp, _ = proxy_tools_request(request, '/internal/api/logs/')
        return resp
