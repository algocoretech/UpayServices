import re
from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils import timezone


DEFAULT_STAFF_MODULES = {
    'dashboard': ['view'],
    'website': ['view'],
    'hero-faq': ['view'],
    'announcements': ['view'],
    'offers': ['view'],
    'testimonials': ['view'],
    'leadership': ['view'],
    'gallery': ['view'],
    'branches': ['view'],
    'customers': ['view'],
}


class AdminUserProfile(models.Model):
    ROLE_CHOICES = [
        ('super_admin', 'Super Admin'),
        ('admin', 'Admin'),
        ('staff', 'Staff'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='admin_profile',
        null=True,
        blank=True,
    )
    user_uid = models.CharField(max_length=128, unique=True, db_index=True)
    user_code = models.CharField(max_length=32, unique=True, blank=True)
    full_name = models.CharField(max_length=140)
    email = models.EmailField(unique=True, db_index=True)
    mobile_number = models.CharField(max_length=24, blank=True, default='')
    photo = models.ImageField(upload_to='admin_users/', blank=True, null=True)
    photo_url = models.URLField(blank=True, default='')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='staff')
    module_permissions = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.full_name} ({self.role})'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.user_code:
            self.user_code = f'USR-{100 + self.id}'
            AdminUserProfile.objects.filter(pk=self.pk).update(user_code=self.user_code)

    @property
    def resolved_photo_url(self):
        if self.photo:
            return self.photo.url
        return self.photo_url


class TrustedDevice(models.Model):
    user_uid = models.CharField(max_length=128, db_index=True)
    device_token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    device_name = models.CharField(max_length=160, blank=True, default='Browser Device')
    browser = models.CharField(max_length=80, blank=True, default='')
    operating_system = models.CharField(max_length=80, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(default=timezone.now)
    last_verified_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-last_used_at']

    def __str__(self):
        return f'{self.user_uid} — {self.device_name} (active={self.is_active})'


class LoginVerification(models.Model):
    PURPOSE_CHOICES = [
        ('device_trust', 'Device Trust Verification'),
        ('first_login', 'First-Time Login Verification'),
    ]

    user_uid = models.CharField(max_length=128, db_index=True)
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    purpose = models.CharField(max_length=32, choices=PURPOSE_CHOICES, default='device_trust')
    pending_challenge_id = models.CharField(max_length=128, unique=True, db_index=True)
    device_name = models.CharField(max_length=160, blank=True, default='')
    browser = models.CharField(max_length=80, blank=True, default='')
    operating_system = models.CharField(max_length=80, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    last_sent_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    is_used = models.BooleanField(default=False)
    challenge_completed = models.BooleanField(default=False)
    attempt_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Verification({self.user_uid}, used={self.is_used})'


class LoginSession(models.Model):
    user_uid = models.CharField(max_length=128, db_index=True)
    session_identifier = models.CharField(max_length=64, db_index=True)
    device = models.ForeignKey(
        TrustedDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions',
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Session({self.user_uid}, active={self.is_active})'


class AdminAuditLog(models.Model):
    actor_uid = models.CharField(max_length=128, blank=True, default='', db_index=True)
    actor_name = models.CharField(max_length=140, blank=True, default='')
    actor_role = models.CharField(max_length=32, blank=True, default='')
    action = models.CharField(max_length=255)
    action_type = models.CharField(max_length=32, default='updated')
    target_module = models.CharField(max_length=80, blank=True, default='')
    target_ref = models.CharField(max_length=80, blank=True, default='')
    details = models.TextField(blank=True, default='')
    outcome = models.CharField(max_length=32, default='Success')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.actor_name}: {self.action} ({self.outcome})'


class ApprovalRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    request_code = models.CharField(max_length=32, unique=True, blank=True)
    requested_by_uid = models.CharField(max_length=128, db_index=True)
    requested_by_name = models.CharField(max_length=140)
    requested_by_role = models.CharField(max_length=32)
    action_summary = models.CharField(max_length=255)
    target_module = models.CharField(max_length=80)
    target_model = models.CharField(max_length=80)
    target_object_id = models.CharField(max_length=64)
    payload_json = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by_uid = models.CharField(max_length=128, blank=True, default='')
    reviewed_by_name = models.CharField(max_length=140, blank=True, default='')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.request_code:
            self.request_code = f'REQ-{8900 + self.id}'
            ApprovalRequest.objects.filter(pk=self.pk).update(request_code=self.request_code)


class PermissionChangeRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    request_code = models.CharField(max_length=32, unique=True, blank=True)
    requested_by_uid = models.CharField(max_length=128)
    requested_by_name = models.CharField(max_length=140)
    target_user_uid = models.CharField(max_length=128)
    target_user_name = models.CharField(max_length=140)
    requested_change = models.CharField(max_length=255)
    proposed_permissions = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by_uid = models.CharField(max_length=128, blank=True, default='')
    reviewed_by_name = models.CharField(max_length=140, blank=True, default='')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.request_code:
            self.request_code = f'PRM-{400 + self.id}'
            PermissionChangeRequest.objects.filter(pk=self.pk).update(request_code=self.request_code)


class Employee(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]

    employee_code = models.CharField(max_length=32, unique=True, blank=True)
    full_name = models.CharField(max_length=140)
    designation = models.CharField(max_length=120)
    department = models.CharField(max_length=120, blank=True, default='')
    joining_date = models.DateField(null=True, blank=True)
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=32, blank=True, default='')
    address = models.TextField(blank=True, default='')
    photo = models.ImageField(upload_to='employees/', blank=True, null=True)
    photo_url = models.URLField(blank=True, default='')
    verification_notes = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.employee_code:
            self.employee_code = f'EMP-{2000 + self.id}'
            Employee.objects.filter(pk=self.pk).update(employee_code=self.employee_code)

    @property
    def resolved_photo_url(self):
        if self.photo:
            return self.photo.url
        return self.photo_url


class Intern(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('inactive', 'Inactive'),
    ]

    intern_code = models.CharField(max_length=32, unique=True, blank=True)
    full_name = models.CharField(max_length=140)
    internship_role = models.CharField(max_length=120)
    college_course = models.CharField(max_length=200, blank=True, default='')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=32, blank=True, default='')
    address = models.TextField(blank=True, default='')
    mentor_name = models.CharField(max_length=140, blank=True, default='')
    mentor_notes = models.TextField(blank=True, default='')
    photo = models.ImageField(upload_to='interns/', blank=True, null=True)
    photo_url = models.URLField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.pk and not self.intern_code:
            with transaction.atomic():
                year = timezone.localdate().year
                serial = AnnualSequenceCounter.next_serial(
                    scope='intern',
                    year=year,
                    existing_codes=Intern.objects.filter(
                        intern_code__regex=rf'^{year}\d+$'
                    ).values_list('intern_code', flat=True),
                    suffix_start=len(str(year)),
                )
                self.intern_code = f'{year}{serial:02d}'
                super().save(*args, **kwargs)
            return
        if self.pk:
            existing_code = Intern.objects.filter(pk=self.pk).values_list('intern_code', flat=True).first()
            if existing_code:
                self.intern_code = existing_code
        super().save(*args, **kwargs)

    @property
    def resolved_photo_url(self):
        if self.photo:
            return self.photo.url
        return self.photo_url


class AnnualSequenceCounter(models.Model):
    """Race-safe annual sequence tracker for backend-generated IDs and certificate numbers."""

    scope = models.CharField(max_length=40)
    year = models.PositiveIntegerField()
    last_serial = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = (('scope', 'year'),)

    def __str__(self):
        return f'{self.scope}:{self.year}={self.last_serial}'

    @classmethod
    def next_serial(cls, *, scope: str, year: int, existing_codes=None, suffix_start: int = 4) -> int:
        with transaction.atomic():
            try:
                counter = cls.objects.select_for_update().get(scope=scope, year=year)
            except cls.DoesNotExist:
                try:
                    with transaction.atomic():
                        cls.objects.create(scope=scope, year=year, last_serial=0)
                except IntegrityError:
                    pass
                counter = cls.objects.select_for_update().get(scope=scope, year=year)

            max_existing = 0
            if existing_codes:
                for code in existing_codes:
                    tail = str(code)[suffix_start:]
                    if tail.isdigit():
                        max_existing = max(max_existing, int(tail))

            next_val = max(counter.last_serial, max_existing) + 1
            counter.last_serial = next_val
            counter.save(update_fields=['last_serial'])
            return next_val


class CandidateDocument(models.Model):
    """Private personal documents attached to an Intern or Employee record (Cloudinary authenticated storage)."""

    OWNER_CHOICES = [
        ('intern', 'Intern'),
        ('employee', 'Employee'),
    ]
    DOCUMENT_TYPE_CHOICES = [
        ('aadhaar', 'Aadhaar Card'),
        ('pan', 'PAN Card'),
        ('noc', 'NOC'),
        ('other', 'Other'),
    ]

    owner_type = models.CharField(max_length=16, choices=OWNER_CHOICES, db_index=True)
    intern = models.ForeignKey(
        Intern,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='documents',
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='documents',
    )
    document_type = models.CharField(max_length=24, choices=DOCUMENT_TYPE_CHOICES)
    custom_label = models.CharField(max_length=120, blank=True, default='')
    cloudinary_public_id = models.CharField(max_length=255)
    resource_type = models.CharField(max_length=24, default='image')
    delivery_type = models.CharField(max_length=24, default='authenticated')
    file_format = models.CharField(max_length=16, blank=True, default='')
    file_size_bytes = models.PositiveIntegerField(default=0)
    original_filename = models.CharField(max_length=255, blank=True, default='')
    uploaded_by_uid = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def display_label(self) -> str:
        if self.document_type == 'other' and (self.custom_label or '').strip():
            return self.custom_label.strip()
        return dict(self.DOCUMENT_TYPE_CHOICES).get(self.document_type, self.document_type)


class CandidateLetter(models.Model):
    """Saved Experience or Internship Letter content linked to a candidate snapshot (no generated PDF stored)."""

    LETTER_TYPE_CHOICES = [
        ('experience', 'Experience Letter'),
        ('internship', 'Internship Letter'),
    ]
    SOURCE_TYPE_CHOICES = [
        ('intern', 'Intern'),
        ('employee', 'Employee'),
    ]

    letter_type = models.CharField(max_length=24, choices=LETTER_TYPE_CHOICES, default='experience')
    source_type = models.CharField(max_length=16, choices=SOURCE_TYPE_CHOICES)
    source_intern = models.ForeignKey(
        Intern,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='letters',
    )
    source_employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='letters',
    )
    candidate_code_snapshot = models.CharField(max_length=32, blank=True, default='')
    recipient_name = models.CharField(max_length=160)
    role_or_designation = models.CharField(max_length=160, blank=True, default='')
    department = models.CharField(max_length=120, blank=True, default='')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    mentor_name = models.CharField(max_length=140, blank=True, default='')
    subject = models.CharField(max_length=220, blank=True, default='')
    letter_date = models.DateField(default=timezone.localdate)
    body_html = models.TextField()
    created_by_uid = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-id']
