from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


INDIAN_MOBILE_VALIDATOR = RegexValidator(
    regex=r'^[6-9]\d{9}$',
    message='Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9.',
)


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SiteConfig(TimeStampedModel):
    """Central verified site identity, contact details, and social links managed via Admin."""

    brand_name = models.CharField(max_length=120, default='UPAY SERVICES')
    tagline = models.CharField(max_length=160, default='Document & Online Services')
    official_email = models.EmailField(blank=True, default='care@upayservices.com')
    website_url = models.URLField(blank=True, default='https://upayservices.com')

    # Unconfirmed contact fields must remain blank until verified by the business.
    primary_phone = models.CharField(max_length=32, blank=True, default='')
    whatsapp_number = models.CharField(max_length=32, blank=True, default='')
    office_address = models.TextField(blank=True, default='')
    working_hours = models.CharField(max_length=160, blank=True, default='')

    # Social links: blank platforms remain hidden on the public website.
    instagram_url = models.URLField(blank=True, default='')
    facebook_url = models.URLField(blank=True, default='')
    linkedin_url = models.URLField(blank=True, default='')
    x_url = models.URLField(blank=True, default='')
    youtube_url = models.URLField(blank=True, default='')

    # Optional Admin overrides for Welcome / About preview sections
    welcome_image = models.ImageField(upload_to='site/welcome/', blank=True, null=True)
    about_image = models.ImageField(upload_to='site/about/', blank=True, null=True)
    about_story_image = models.ImageField(upload_to='site/about_story/', blank=True, null=True)

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Site Configuration'
        verbose_name_plural = 'Site Configuration'

    def __str__(self):
        return f'{self.brand_name} (Active: {self.is_active})'


class HeroSlide(TimeStampedModel):
    title = models.CharField(max_length=180)
    description = models.TextField()
    image = models.ImageField(upload_to='hero/', blank=True, null=True)
    image_url = models.URLField(blank=True, default='')
    cta_label = models.CharField(max_length=80, blank=True, default='')
    cta_url = models.CharField(max_length=255, blank=True, default='')
    secondary_cta_label = models.CharField(max_length=80, blank=True, default='')
    secondary_cta_url = models.CharField(max_length=255, blank=True, default='')
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return self.title

    @property
    def resolved_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url


class ServiceCategory(TimeStampedModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True, default='')
    icon_name = models.CharField(max_length=64, blank=True, default='category')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Service Categories'

    def __str__(self):
        return self.name


class Service(TimeStampedModel):
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.CASCADE,
        related_name='services',
    )
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    service_code = models.CharField(max_length=32, blank=True, default='')
    short_description = models.TextField()
    image = models.ImageField(upload_to='services/', blank=True, null=True)
    image_url = models.URLField(blank=True, default='')
    icon_name = models.CharField(max_length=64, blank=True, default='description')
    cta_label = models.CharField(max_length=60, blank=True, default='Know More')
    turnaround_note = models.CharField(max_length=120, blank=True, default='')
    detail_page_url = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Optional custom static detail page path/URL.',
    )
    has_detail_page = models.BooleanField(default=False)
    introduction = models.TextField(blank=True, default='')
    eligibility = models.TextField(blank=True, default='')
    required_documents = models.TextField(blank=True, default='')
    process_steps = models.TextField(blank=True, default='')
    fees_note = models.TextField(blank=True, default='')
    processing_time = models.CharField(max_length=160, blank=True, default='')
    important_notes = models.TextField(blank=True, default='')
    disclaimer = models.TextField(blank=True, default='')

    is_featured = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

    @property
    def resolved_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url


class Branch(TimeStampedModel):
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=40, blank=True, default='')
    address_line = models.CharField(max_length=255)
    locality = models.CharField(max_length=120, blank=True, default='')
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=120)
    pin_code = models.CharField(max_length=12, blank=True, default='')
    phone = models.CharField(max_length=32, blank=True, default='')
    whatsapp = models.CharField(max_length=32, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    working_hours = models.CharField(max_length=160, blank=True, default='')
    weekly_off = models.CharField(max_length=80, blank=True, default='')
    map_url = models.URLField(blank=True, default='')
    photo = models.ImageField(upload_to='branches/', blank=True, null=True)
    public_contact_person = models.CharField(max_length=120, blank=True, default='')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Branches'

    def __str__(self):
        return f'{self.name} ({self.city})'


class TeamMember(TimeStampedModel):
    TIER_CHOICES = [
        ('founder', 'Founder / CEO'),
        ('leadership', 'Leadership Team'),
        ('member', 'Team Member'),
    ]
    name = models.CharField(max_length=120)
    designation = models.CharField(max_length=120)
    department = models.CharField(max_length=120, blank=True, default='')
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, default='member')
    short_bio = models.TextField(blank=True, default='')
    photo = models.ImageField(upload_to='team/', blank=True, null=True)
    linkedin_url = models.URLField(blank=True, default='')
    display_order = models.PositiveIntegerField(default=0)
    has_publish_consent = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'{self.name} — {self.designation}'


class RegistrationCertification(TimeStampedModel):
    name = models.CharField(max_length=160)
    issuing_authority = models.CharField(max_length=160)
    registration_number = models.CharField(max_length=120, blank=True, default='')
    status_label = models.CharField(max_length=80, blank=True, default='')
    document_url = models.URLField(blank=True, default='')
    document_file = models.FileField(upload_to='registrations/', blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    is_public_approved = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']
        verbose_name = 'Registration / Certification'
        verbose_name_plural = 'Registrations & Certifications'

    def __str__(self):
        return self.name


class CompanyStat(TimeStampedModel):
    label = models.CharField(max_length=120)
    value = models.CharField(max_length=60)
    date_context = models.CharField(max_length=120, blank=True, default='')
    display_order = models.PositiveIntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'{self.label}: {self.value}'


class NoticeAnnouncement(TimeStampedModel):
    label = models.CharField(max_length=60, default='Update')
    title = models.CharField(max_length=180)
    summary = models.TextField()
    status_label = models.CharField(max_length=80, blank=True, default='')
    cta_label = models.CharField(max_length=60, blank=True, default='')
    cta_url = models.CharField(max_length=255, blank=True, default='')
    publish_date = models.DateField(default=timezone.localdate)
    expires_at = models.DateTimeField(blank=True, null=True)
    display_position = models.CharField(
        max_length=24,
        choices=[('slider', 'Slider'), ('scrolling', 'Scrolling List')],
        default='slider',
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', '-publish_date']
        verbose_name = 'Notice / Announcement'
        verbose_name_plural = 'Notices & Announcements'

    def __str__(self):
        return self.title


class OfferPromotion(TimeStampedModel):
    label = models.CharField(max_length=60, default='Special Offer')
    title = models.CharField(max_length=180)
    description = models.TextField()
    discount_label = models.CharField(max_length=80, blank=True, default='')
    validity_text = models.CharField(max_length=120, blank=True, default='')
    promo_code = models.CharField(max_length=40, blank=True, default='')
    terms = models.TextField(blank=True, default='')
    cta_label = models.CharField(max_length=60, blank=True, default='Enquire Now')
    cta_url = models.CharField(max_length=255, blank=True, default='/contact/')
    banner_image = models.ImageField(upload_to='offers/', blank=True, null=True)
    start_date = models.DateField(blank=True, null=True)
    expires_at = models.DateTimeField(blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']
        verbose_name = 'Offer / Promotion'
        verbose_name_plural = 'Offers & Promotions'

    def __str__(self):
        return self.title


class Testimonial(TimeStampedModel):
    customer_name = models.CharField(max_length=120)
    designation = models.CharField(max_length=120, blank=True, default='')
    service_name = models.CharField(max_length=160, blank=True, default='')
    location = models.CharField(max_length=120, blank=True, default='')
    customer_photo = models.ImageField(upload_to='testimonials/', blank=True, null=True)
    customer_photo_url = models.URLField(blank=True, default='')
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    review_date = models.DateField(blank=True, null=True)
    has_consent = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return f'{self.customer_name} ({self.location})'


class FAQ(TimeStampedModel):
    SCOPE_CHOICES = [
        ('home', 'Homepage'),
        ('contact', 'Contact Page'),
        ('both', 'Both'),
    ]
    question = models.CharField(max_length=255)
    answer = models.TextField()
    page_scope = models.CharField(max_length=16, choices=SCOPE_CHOICES, default='both')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'id']
        verbose_name = 'FAQ'
        verbose_name_plural = 'FAQs'

    def __str__(self):
        return self.question


class GalleryItem(TimeStampedModel):
    title = models.CharField(max_length=160)
    caption = models.CharField(max_length=255, blank=True, default='')
    category = models.CharField(max_length=80, blank=True, default='')
    image = models.ImageField(upload_to='gallery/', blank=True, null=True)
    image_url = models.URLField(blank=True, default='')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title

    @property
    def resolved_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url


class Inquiry(TimeStampedModel):
    STATUS_CHOICES = [
        ('new', 'New'),
        ('in_review', 'In Review'),
        ('resolved', 'Resolved'),
    ]
    reference_id = models.CharField(max_length=32, unique=True, db_index=True)
    full_name = models.CharField(max_length=120)
    mobile_number = models.CharField(max_length=10, validators=[INDIAN_MOBILE_VALIDATOR])
    email = models.EmailField(blank=True, default='')
    service_category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='inquiries',
    )
    service_name_snapshot = models.CharField(max_length=160, blank=True, default='')
    message = models.TextField()
    privacy_consent = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    source = models.CharField(max_length=40, blank=True, default='website')
    assigned_staff_uid = models.CharField(max_length=128, blank=True, default='')
    assigned_staff_name = models.CharField(max_length=120, blank=True, default='')
    follow_up_date = models.DateField(blank=True, null=True)
    internal_notes = models.TextField(blank=True, default='')
    notification_sent = models.BooleanField(default=False)
    client_ip = models.GenericIPAddressField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Inquiries'

    def __str__(self):
        return f'{self.reference_id} — {self.full_name}'


class LegalPolicy(TimeStampedModel):
    SLUG_CHOICES = [
        ('privacy-policy', 'Privacy Policy'),
        ('terms', 'Terms & Conditions'),
        ('disclaimer', 'Disclaimer'),
        ('cookie-policy', 'Cookie Policy'),
        ('refund-policy', 'Refund & Cancellation Policy'),
    ]
    slug = models.SlugField(max_length=60, choices=SLUG_CHOICES, unique=True)
    title = models.CharField(max_length=160)
    body_html = models.TextField(
        help_text='Approved, placeholder-free policy content. Drafts with placeholders must not be published.',
    )
    effective_date = models.DateField(blank=True, null=True)
    is_approved = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Legal Policy'
        verbose_name_plural = 'Legal Policies'

    def __str__(self):
        return f'{self.title} (Published: {self.is_published and self.is_approved})'


class CertificateRecord(TimeStampedModel):
    STATUS_CHOICES = [
        ('valid', 'Valid'),
        ('revoked', 'Revoked'),
    ]
    SOURCE_TYPE_CHOICES = [
        ('intern', 'Intern'),
        ('employee', 'Employee'),
    ]
    certificate_number = models.CharField(max_length=64, unique=True, db_index=True)
    recipient_name = models.CharField(max_length=160)
    certificate_type = models.CharField(max_length=160)
    category = models.CharField(
        max_length=24,
        choices=[('intern', 'Internship'), ('employee', 'Employee'), ('experience', 'Experience Letter')],
        default='employee',
    )
    source_type = models.CharField(max_length=16, choices=SOURCE_TYPE_CHOICES, blank=True, default='')
    source_intern = models.ForeignKey(
        'admin_api.Intern',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificates',
    )
    source_employee = models.ForeignKey(
        'admin_api.Employee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificates',
    )
    candidate_code_snapshot = models.CharField(max_length=32, blank=True, default='')
    role_or_designation = models.CharField(max_length=160, blank=True, default='')
    department = models.CharField(max_length=120, blank=True, default='')
    mentor_name = models.CharField(max_length=140, blank=True, default='')
    start_date = models.DateField(blank=True, null=True)
    completion_date = models.DateField(blank=True, null=True)
    remarks = models.TextField(blank=True, default='')
    issuing_organization = models.CharField(max_length=160, default='UPAY SERVICES')
    issue_date = models.DateField()
    issued_by_uid = models.CharField(max_length=128, blank=True, default='')
    issued_by_name = models.CharField(max_length=140, blank=True, default='')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='valid')
    revoked_at = models.DateTimeField(null=True, blank=True)
    revocation_reason = models.CharField(max_length=255, blank=True, default='')
    is_public_verifiable = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.certificate_number} ({self.status})'


class SEOMetadata(TimeStampedModel):
    page_key = models.SlugField(max_length=80, unique=True)
    meta_title = models.CharField(max_length=160)
    meta_description = models.CharField(max_length=320)
    canonical_url = models.URLField(blank=True, default='')
    robots_directive = models.CharField(max_length=64, default='index, follow')

    class Meta:
        verbose_name = 'SEO Metadata'
        verbose_name_plural = 'SEO Metadata'

    def __str__(self):
        return self.page_key
