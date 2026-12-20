from django.contrib import admin
from .models import TrackingAccessLog, TrackingAttemptState


@admin.register(TrackingAttemptState)
class TrackingAttemptStateAdmin(admin.ModelAdmin):
    list_display = ('identifier_type', 'identifier_hash', 'failed_attempts', 'lockout_tier', 'locked_until', 'last_attempt_at')
    list_filter = ('identifier_type', 'lockout_tier')
    readonly_fields = ('identifier_type', 'identifier_hash', 'last_attempt_at')


@admin.register(TrackingAccessLog)
class TrackingAccessLogAdmin(admin.ModelAdmin):
    list_display = ('application_number_masked', 'outcome', 'flow', 'client_ip', 'created_at')
    list_filter = ('outcome', 'flow', 'created_at')
    readonly_fields = ('application_number_masked', 'outcome', 'flow', 'client_ip', 'created_at')
