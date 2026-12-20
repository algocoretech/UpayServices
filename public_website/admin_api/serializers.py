from django.conf import settings
from rest_framework import serializers
from website.legal_safety import find_unresolved_legal_placeholders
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
from .cloudinary_service import resign_cloudinary_url_if_authenticated
from .permissions import get_effective_permissions
from .models import (
    AdminAuditLog,
    AdminUserProfile,
    ApprovalRequest,
    CandidateDocument,
    CandidateLetter,
    Employee,
    Intern,
    PermissionChangeRequest,
)


class SiteConfigAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteConfig
        fields = '__all__'


class HeroSlideAdminSerializer(serializers.ModelSerializer):
    resolved_image_url = serializers.ReadOnlyField()

    class Meta:
        model = HeroSlide
        fields = '__all__'


class ServiceCategoryAdminSerializer(serializers.ModelSerializer):
    service_count = serializers.SerializerMethodField()

    class Meta:
        model = ServiceCategory
        fields = '__all__'

    def get_service_count(self, obj):
        return obj.services.count()


class ServiceAdminSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    resolved_image_url = serializers.ReadOnlyField()

    class Meta:
        model = Service
        fields = '__all__'


class BranchAdminSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Branch
        fields = '__all__'

    def get_photo_url(self, obj):
        return obj.photo.url if obj.photo else ''


class TeamMemberAdminSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = TeamMember
        fields = '__all__'

    def get_photo_url(self, obj):
        return obj.photo.url if obj.photo else ''


class RegistrationAdminSerializer(serializers.ModelSerializer):
    document_file_url = serializers.SerializerMethodField()

    class Meta:
        model = RegistrationCertification
        fields = '__all__'

    def get_document_file_url(self, obj):
        return obj.document_file.url if obj.document_file else ''


class CompanyStatAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyStat
        fields = '__all__'


class NoticeAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = NoticeAnnouncement
        fields = '__all__'


class OfferAdminSerializer(serializers.ModelSerializer):
    banner_image_url = serializers.SerializerMethodField()

    class Meta:
        model = OfferPromotion
        fields = '__all__'

    def get_banner_image_url(self, obj):
        return obj.banner_image.url if obj.banner_image else ''


class TestimonialAdminSerializer(serializers.ModelSerializer):
    resolved_photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Testimonial
        fields = '__all__'

    def get_resolved_photo_url(self, obj):
        if obj.customer_photo:
            return obj.customer_photo.url
        return obj.customer_photo_url or ''


class FAQAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = '__all__'


class GalleryItemAdminSerializer(serializers.ModelSerializer):
    resolved_image_url = serializers.ReadOnlyField()

    class Meta:
        model = GalleryItem
        fields = '__all__'


class InquiryAdminSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='service_category.name', read_only=True, default='')

    class Meta:
        model = Inquiry
        fields = '__all__'
        read_only_fields = ('reference_id', 'created_at', 'updated_at')


class LegalPolicyAdminSerializer(serializers.ModelSerializer):
    has_unresolved_placeholders = serializers.SerializerMethodField()
    unresolved_items = serializers.SerializerMethodField()

    class Meta:
        model = LegalPolicy
        fields = '__all__'

    def get_unresolved_items(self, obj):
        return find_unresolved_legal_placeholders(obj.body_html)

    def get_has_unresolved_placeholders(self, obj):
        return bool(self.get_unresolved_items(obj))


class CertificateAdminSerializer(serializers.ModelSerializer):
    preview_path = serializers.SerializerMethodField()

    class Meta:
        model = CertificateRecord
        fields = '__all__'

    def get_preview_path(self, obj):
        return f'/api/admin/certificates/{obj.id}/preview/'


class SEOMetadataAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = SEOMetadata
        fields = '__all__'


class CandidateDocumentSerializer(serializers.ModelSerializer):
    document_type_label = serializers.CharField(source='get_document_type_display', read_only=True)
    display_label = serializers.CharField(read_only=True)
    download_path = serializers.SerializerMethodField()

    class Meta:
        model = CandidateDocument
        fields = [
            'id',
            'owner_type',
            'document_type',
            'document_type_label',
            'custom_label',
            'display_label',
            'file_format',
            'file_size_bytes',
            'original_filename',
            'download_path',
            'created_at',
        ]
        read_only_fields = fields

    def get_download_path(self, obj):
        return f'/api/admin/candidate-documents/{obj.id}/download/'


class EmployeeAdminSerializer(serializers.ModelSerializer):
    resolved_photo_url = serializers.SerializerMethodField()
    documents = CandidateDocumentSerializer(many=True, read_only=True)
    document_count = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = '__all__'
        read_only_fields = ('employee_code', 'created_at', 'updated_at')

    def get_resolved_photo_url(self, obj):
        return resign_cloudinary_url_if_authenticated(obj.resolved_photo_url)

    def get_document_count(self, obj):
        return obj.documents.count()


class InternAdminSerializer(serializers.ModelSerializer):
    resolved_photo_url = serializers.SerializerMethodField()
    documents = CandidateDocumentSerializer(many=True, read_only=True)
    document_count = serializers.SerializerMethodField()

    class Meta:
        model = Intern
        fields = '__all__'
        read_only_fields = ('intern_code', 'created_at', 'updated_at')

    def get_resolved_photo_url(self, obj):
        return resign_cloudinary_url_if_authenticated(obj.resolved_photo_url)

    def get_document_count(self, obj):
        return obj.documents.count()


class CandidateLetterSerializer(serializers.ModelSerializer):
    letter_type_label = serializers.CharField(source='get_letter_type_display', read_only=True)

    class Meta:
        model = CandidateLetter
        fields = '__all__'
        read_only_fields = (
            'source_type',
            'source_intern',
            'source_employee',
            'candidate_code_snapshot',
            'recipient_name',
            'role_or_designation',
            'department',
            'start_date',
            'end_date',
            'mentor_name',
            'created_by_uid',
            'created_at',
            'updated_at',
        )


class AdminUserProfileSerializer(serializers.ModelSerializer):
    resolved_photo_url = serializers.SerializerMethodField()
    effective_permissions = serializers.SerializerMethodField()

    class Meta:
        model = AdminUserProfile
        fields = [
            'id', 'user_uid', 'user_code', 'full_name', 'email', 'mobile_number',
            'photo', 'photo_url', 'resolved_photo_url', 'role', 'module_permissions',
            'effective_permissions', 'is_active', 'last_login_at', 'created_at', 'updated_at',
        ]
        read_only_fields = ('user_code', 'last_login_at', 'created_at', 'updated_at')

    def get_resolved_photo_url(self, obj):
        return resign_cloudinary_url_if_authenticated(obj.resolved_photo_url)

    def get_effective_permissions(self, obj):
        return get_effective_permissions(obj)


class AdminAuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminAuditLog
        fields = '__all__'


class ApprovalRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovalRequest
        fields = '__all__'
        read_only_fields = (
            'request_code', 'requested_by_uid', 'requested_by_name', 'requested_by_role',
            'status', 'reviewed_by_uid', 'reviewed_by_name', 'reviewed_at', 'created_at', 'updated_at',
        )


class PermissionChangeRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PermissionChangeRequest
        fields = '__all__'
        read_only_fields = (
            'request_code', 'requested_by_uid', 'requested_by_name', 'status',
            'reviewed_by_uid', 'reviewed_by_name', 'reviewed_at', 'created_at',
        )
