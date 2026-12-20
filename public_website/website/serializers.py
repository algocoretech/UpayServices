from rest_framework import serializers
from .models import (
    Branch,
    CertificateRecord,
    CompanyStat,
    FAQ,
    GalleryItem,
    HeroSlide,
    Inquiry,
    NoticeAnnouncement,
    OfferPromotion,
    RegistrationCertification,
    Service,
    ServiceCategory,
    SiteConfig,
    TeamMember,
    Testimonial,
)


class SiteConfigSerializer(serializers.ModelSerializer):
    social_links = serializers.SerializerMethodField()

    class Meta:
        model = SiteConfig
        fields = [
            'brand_name',
            'tagline',
            'official_email',
            'website_url',
            'primary_phone',
            'whatsapp_number',
            'office_address',
            'working_hours',
            'social_links',
        ]

    def get_social_links(self, obj):
        items = [
            ('instagram', 'Instagram', obj.instagram_url),
            ('facebook', 'Facebook', obj.facebook_url),
            ('linkedin', 'LinkedIn', obj.linkedin_url),
            ('x', 'X', obj.x_url),
            ('youtube', 'YouTube', obj.youtube_url),
        ]
        return [{'platform': p, 'label': lbl, 'url': u} for p, lbl, u in items if u]


class HeroSlideSerializer(serializers.ModelSerializer):
    image_url = serializers.CharField(source='resolved_image_url', read_only=True)

    class Meta:
        model = HeroSlide
        fields = [
            'id',
            'title',
            'description',
            'image_url',
            'cta_label',
            'cta_url',
            'secondary_cta_label',
            'secondary_cta_url',
            'display_order',
        ]


class ServiceCategorySerializer(serializers.ModelSerializer):
    service_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ServiceCategory
        fields = ['id', 'name', 'slug', 'description', 'icon_name', 'display_order', 'service_count']


class ServiceSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    image_url = serializers.CharField(source='resolved_image_url', read_only=True)

    class Meta:
        model = Service
        fields = [
            'id',
            'name',
            'slug',
            'category',
            'category_name',
            'category_slug',
            'short_description',
            'image_url',
            'icon_name',
            'cta_label',
            'turnaround_note',
            'detail_page_url',
            'has_detail_page',
            'is_featured',
            'display_order',
        ]


class BranchSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Branch
        fields = [
            'id',
            'name',
            'code',
            'address_line',
            'locality',
            'city',
            'state',
            'pin_code',
            'phone',
            'whatsapp',
            'email',
            'working_hours',
            'weekly_off',
            'map_url',
            'photo_url',
            'public_contact_person',
            'display_order',
        ]

    def get_photo_url(self, obj):
        return obj.photo.url if obj.photo else ''


class TeamMemberSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = TeamMember
        fields = ['id', 'name', 'designation', 'tier', 'short_bio', 'photo_url', 'linkedin_url', 'display_order']

    def get_photo_url(self, obj):
        return obj.photo.url if obj.photo else ''


class RegistrationCertificationSerializer(serializers.ModelSerializer):
    document_link = serializers.SerializerMethodField()

    class Meta:
        model = RegistrationCertification
        fields = ['id', 'name', 'issuing_authority', 'registration_number', 'status_label', 'document_link', 'display_order']

    def get_document_link(self, obj):
        if obj.document_file:
            return obj.document_file.url
        return obj.document_url


class CompanyStatSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyStat
        fields = ['id', 'label', 'value', 'date_context', 'display_order']


class NoticeAnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = NoticeAnnouncement
        fields = ['id', 'label', 'title', 'summary', 'status_label', 'cta_label', 'cta_url', 'publish_date', 'display_order']


class OfferPromotionSerializer(serializers.ModelSerializer):
    banner_url = serializers.SerializerMethodField()

    class Meta:
        model = OfferPromotion
        fields = ['id', 'label', 'title', 'description', 'validity_text', 'promo_code', 'terms', 'cta_label', 'cta_url', 'banner_url', 'display_order']

    def get_banner_url(self, obj):
        return obj.banner_image.url if obj.banner_image else ''


class TestimonialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = ['id', 'customer_name', 'location', 'quote', 'rating', 'display_order']


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = ['id', 'question', 'answer', 'page_scope', 'display_order']


class GalleryItemSerializer(serializers.ModelSerializer):
    image_url = serializers.CharField(source='resolved_image_url', read_only=True)

    class Meta:
        model = GalleryItem
        fields = ['id', 'title', 'caption', 'category', 'image_url', 'display_order']


class InquiryCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=120, trim_whitespace=True)
    mobile_number = serializers.RegexField(
        regex=r'^[6-9]\d{9}$',
        error_messages={'invalid': 'Please enter a valid 10-digit Indian mobile number.'},
    )
    email = serializers.EmailField(required=False, allow_blank=True)
    service_category_id = serializers.IntegerField()
    message = serializers.CharField(min_length=5, max_length=3000, trim_whitespace=True)
    privacy_consent = serializers.BooleanField()
    captcha_code = serializers.CharField(max_length=12, trim_whitespace=True)

    def validate_privacy_consent(self, value):
        if not value:
            raise serializers.ValidationError('You must agree to the Privacy Policy to submit an inquiry.')
        return value


class CertificateVerifySerializer(serializers.ModelSerializer):
    class Meta:
        model = CertificateRecord
        fields = [
            'certificate_number',
            'recipient_name',
            'certificate_type',
            'category',
            'role_or_designation',
            'department',
            'issuing_organization',
            'issue_date',
            'status',
        ]
