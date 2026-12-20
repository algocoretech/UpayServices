from django.db import models


class ToolsUserProfile(models.Model):
    """Authorized Firebase user profile allowed to access the standalone Tools website."""

    user_uid = models.CharField(max_length=128, unique=True, db_index=True)
    user_code = models.CharField(max_length=32, unique=True, blank=True)
    full_name = models.CharField(max_length=140)
    email = models.EmailField(unique=True, db_index=True)
    mobile_number = models.CharField(max_length=24, blank=True, default='')
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default='')
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_by_uid = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.full_name} ({self.email})'

    def save(self, *args, **kwargs):
        self.email = (self.email or '').strip().lower()
        super().save(*args, **kwargs)
        if not self.user_code:
            self.user_code = f'TLS-{100 + self.id}'
            ToolsUserProfile.objects.filter(pk=self.pk).update(user_code=self.user_code)


class ToolsLoginAttemptState(models.Model):
    """Persistent server-side wrong-password counter & escalating lockout state (5 -> 30m -> 24h)."""

    IDENTIFIER_TYPES = [
        ('email', 'Normalized Email'),
        ('ip', 'Client IP'),
    ]

    identifier_type = models.CharField(max_length=16, choices=IDENTIFIER_TYPES)
    identifier_hash = models.CharField(max_length=64, db_index=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    lockout_tier = models.PositiveSmallIntegerField(
        default=0,
        help_text='0 = unlocked, 1 = 30-min lock, 2 = 24-hr lock',
    )
    locked_until = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = (('identifier_type', 'identifier_hash'),)

    def __str__(self):
        return f'{self.identifier_type}:{self.identifier_hash[:10]} tier={self.lockout_tier}'


class PortalTool(models.Model):
    """Published tool package stored outside source code and served via controlled sandbox routes."""

    PACKAGE_TYPE_CHOICES = [
        ('html', 'Single HTML File'),
        ('zip', 'ZIP Asset Package'),
    ]

    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True, default='')
    icon = models.CharField(max_length=60, default='build')
    legacy_route = models.CharField(max_length=120, blank=True, default='', db_index=True)
    storage_dir = models.CharField(max_length=255)
    entrypoint = models.CharField(max_length=255, default='index.html')
    package_type = models.CharField(max_length=16, choices=PACKAGE_TYPE_CHOICES, default='html')
    package_size_bytes = models.PositiveIntegerField(default=0)
    file_count = models.PositiveIntegerField(default=1)
    display_order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_by_uid = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', 'name']

    def __str__(self):
        return f'{self.name} ({self.slug})'


class ToolsAuditLog(models.Model):
    """Non-sensitive security & administrative audit log for the standalone Tools service."""

    EVENT_CHOICES = [
        ('login_success', 'Login Success'),
        ('login_failed', 'Login Failed'),
        ('login_locked', 'Account Locked'),
        ('email_unverified', 'Email Unverified'),
        ('login_denied', 'Access Denied'),
        ('logout', 'Logout'),
        ('password_changed', 'Password Changed'),
        ('tool_open', 'Tool Opened'),
        ('user_created', 'Tools User Created'),
        ('user_updated', 'Tools User Updated'),
        ('user_disabled', 'Tools User Disabled'),
        ('tool_published', 'Tool Published'),
        ('tool_updated', 'Tool Updated'),
        ('tool_deactivated', 'Tool Deactivated'),
        ('tool_deleted', 'Tool Deleted'),
    ]

    actor_uid = models.CharField(max_length=128, blank=True, default='', db_index=True)
    target_ref = models.CharField(max_length=160, blank=True, default='')
    event_type = models.CharField(max_length=24, choices=EVENT_CHOICES, db_index=True)
    detail = models.CharField(max_length=255, blank=True, default='')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.event_type} ({self.target_ref}) @ {self.created_at:%Y-%m-%d %H:%M}'
