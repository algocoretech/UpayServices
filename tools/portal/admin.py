from django.contrib import admin

from .models import PortalTool, ToolsAuditLog, ToolsLoginAttemptState, ToolsUserProfile

admin.site.register(ToolsUserProfile)
admin.site.register(PortalTool)
admin.site.register(ToolsLoginAttemptState)
admin.site.register(ToolsAuditLog)
