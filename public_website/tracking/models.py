from django.db import models


class TrackingAttemptState(models.Model):
    """Server-side failed-attempt counter and lockout state (30 min -> 24 hr)."""

    IDENTIFIER_TYPES = [
        ('app_number', 'Application Number'),
        ('mobile', 'Mobile Number'),
    ]
    identifier_type = models.CharField(max_length=20, choices=IDENTIFIER_TYPES)
    identifier_hash = models.CharField(max_length=64, db_index=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    lockout_tier = models.PositiveSmallIntegerField(
        default=0,
        help_text='0 = unlocked, 1 = 30-min lockout, 2 = 24-hour lockout',
    )
    locked_until = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('identifier_type', 'identifier_hash')

    def __str__(self):
        return f'{self.identifier_type}:{self.identifier_hash[:10]} tier={self.lockout_tier}'


class TrackingAccessLog(models.Model):
    """Privacy-safe audit log of tracking verification attempts."""

    OUTCOME_CHOICES = [
        ('verified', 'Verified'),
        ('no_match', 'No Match'),
        ('locked', 'Locked'),
        ('external_error', 'External API Unavailable'),
    ]
    application_number_masked = models.CharField(max_length=64, blank=True, default='')
    outcome = models.CharField(max_length=24, choices=OUTCOME_CHOICES)
    flow = models.CharField(max_length=20, default='flow_a')
    client_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.outcome} ({self.flow}) @ {self.created_at:%Y-%m-%d %H:%M}'
