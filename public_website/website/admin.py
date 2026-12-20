from django.contrib import admin
from .models import (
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


@admin.register(SiteConfig)
class SiteConfigAdmin(admin.ModelAdmin):
    list_display = ('brand_name', 'official_email', 'primary_phone', 'is_active', 'updated_at')
    list_filter = ('is_active',)


@admin.register(HeroSlide)
class HeroSlideAdmin(admin.ModelAdmin):
    list_display = ('title', 'display_order', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    list_editable = ('display_order', 'is_active')
    search_fields = ('title', 'description')


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order', 'is_active')
    list_filter = ('is_active',)
    list_editable = ('display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'is_featured', 'has_detail_page', 'display_order', 'is_active')
    list_filter = ('category', 'is_featured', 'has_detail_page', 'is_active')
    list_editable = ('is_featured', 'display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name', 'short_description')


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'city', 'state', 'phone', 'display_order', 'is_active')
    list_filter = ('state', 'city', 'is_active')
    list_editable = ('display_order', 'is_active')
    search_fields = ('name', 'code', 'city', 'address_line')


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'designation', 'tier', 'has_publish_consent', 'display_order', 'is_active')
    list_filter = ('tier', 'has_publish_consent', 'is_active')
    list_editable = ('display_order', 'is_active')
    search_fields = ('name', 'designation')


@admin.register(RegistrationCertification)
class RegistrationCertificationAdmin(admin.ModelAdmin):
    list_display = ('name', 'issuing_authority', 'status_label', 'is_public_approved', 'display_order', 'is_active')
    list_filter = ('is_public_approved', 'is_active')
    list_editable = ('display_order', 'is_active')


@admin.register(CompanyStat)
class CompanyStatAdmin(admin.ModelAdmin):
    list_display = ('label', 'value', 'date_context', 'is_verified', 'display_order', 'is_active')
    list_filter = ('is_verified', 'is_active')
    list_editable = ('display_order', 'is_active')


@admin.register(NoticeAnnouncement)
class NoticeAnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'label', 'publish_date', 'expires_at', 'display_order', 'is_active')
    list_filter = ('is_active', 'publish_date')
    list_editable = ('display_order', 'is_active')
    search_fields = ('title', 'summary')


@admin.register(OfferPromotion)
class OfferPromotionAdmin(admin.ModelAdmin):
    list_display = ('title', 'label', 'promo_code', 'expires_at', 'display_order', 'is_active')
    list_filter = ('is_active',)
    list_editable = ('display_order', 'is_active')
    search_fields = ('title', 'promo_code')


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ('customer_name', 'location', 'rating', 'has_consent', 'display_order', 'is_active')
    list_filter = ('has_consent', 'is_active', 'rating')
    list_editable = ('display_order', 'is_active')


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'page_scope', 'display_order', 'is_active')
    list_filter = ('page_scope', 'is_active')
    list_editable = ('display_order', 'is_active')
    search_fields = ('question', 'answer')


@admin.register(GalleryItem)
class GalleryItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'display_order', 'is_active')
    list_filter = ('category', 'is_active')
    list_editable = ('display_order', 'is_active')


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ('reference_id', 'full_name', 'mobile_number', 'service_name_snapshot', 'status', 'notification_sent', 'created_at')
    list_filter = ('status', 'notification_sent', 'created_at')
    readonly_fields = ('reference_id', 'created_at', 'updated_at', 'client_ip')
    search_fields = ('reference_id', 'full_name', 'mobile_number', 'email')


@admin.register(LegalPolicy)
class LegalPolicyAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'effective_date', 'is_approved', 'is_published', 'updated_at')
    list_filter = ('is_approved', 'is_published')


@admin.register(CertificateRecord)
class CertificateRecordAdmin(admin.ModelAdmin):
    list_display = ('certificate_number', 'recipient_name', 'certificate_type', 'issue_date', 'status', 'is_public_verifiable')
    list_filter = ('status', 'is_public_verifiable')
    search_fields = ('certificate_number', 'recipient_name')


@admin.register(SEOMetadata)
class SEOMetadataAdmin(admin.ModelAdmin):
    list_display = ('page_key', 'meta_title', 'robots_directive', 'updated_at')
    search_fields = ('page_key', 'meta_title')
