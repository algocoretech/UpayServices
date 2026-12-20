from django.contrib import admin
from .models import (
    AdminAuditLog,
    AdminUserProfile,
    ApprovalRequest,
    Employee,
    Intern,
    LoginSession,
    LoginVerification,
    PermissionChangeRequest,
    TrustedDevice,
)

admin.site.register(AdminUserProfile)
admin.site.register(TrustedDevice)
admin.site.register(LoginVerification)
admin.site.register(LoginSession)
admin.site.register(AdminAuditLog)
admin.site.register(ApprovalRequest)
admin.site.register(PermissionChangeRequest)
admin.site.register(Employee)
admin.site.register(Intern)
