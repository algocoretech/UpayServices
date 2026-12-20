from django.urls import path
from . import auth_views, views

urlpatterns = [
    # Authentication & Trusted Devices
    path('auth/csrf/', auth_views.AdminCsrfAPIView.as_view(), name='admin_auth_csrf'),
    path('auth/login/', auth_views.AdminLoginAPIView.as_view(), name='admin_auth_login'),
    path('auth/verification-status/', auth_views.AdminVerificationStatusAPIView.as_view(), name='admin_auth_verification_status'),
    path('auth/resend-verification/', auth_views.AdminResendVerificationAPIView.as_view(), name='admin_auth_resend_verification'),
    path('auth/verify-link/', auth_views.AdminVerifyLinkAPIView.as_view(), name='admin_auth_verify_link'),
    path('auth/complete-login/', auth_views.AdminCompletePendingLoginAPIView.as_view(), name='admin_auth_complete_login'),
    path('auth/logout/', auth_views.AdminLogoutAPIView.as_view(), name='admin_auth_logout'),
    path('auth/password-reset-ack/', auth_views.AdminPasswordResetAckAPIView.as_view(), name='admin_auth_password_reset_ack'),
    path('auth/me/', auth_views.AdminMeAPIView.as_view(), name='admin_auth_me'),
    path('auth/devices/<int:device_id>/revoke/', auth_views.AdminDeviceRevokeAPIView.as_view(), name='admin_auth_device_revoke'),

    # Dashboard & Uploads
    path('dashboard/summary/', views.AdminDashboardSummaryAPIView.as_view(), name='admin_dashboard_summary'),
    path('uploads/', views.AdminFileUploadAPIView.as_view(), name='admin_file_upload'),

    # Site Configuration, Legal, Registrations, Stats, SEO
    path('site-config/', views.SiteConfigAdminAPIView.as_view(), name='admin_site_config'),
    path('legal-policies/', views.LegalPolicyAdminView.as_view(), name='admin_legal_policy_list'),
    path('legal-policies/<int:pk>/', views.LegalPolicyAdminView.as_view(), name='admin_legal_policy_detail'),
    path('legal-policies/<int:pk>/approve/', views.LegalPolicyApproveView.as_view(), name='admin_legal_policy_approve'),
    path('registrations/', views.RegistrationAdminView.as_view(), name='admin_registration_list'),
    path('registrations/<int:pk>/', views.RegistrationAdminView.as_view(), name='admin_registration_detail'),
    path('stats/', views.CompanyStatAdminView.as_view(), name='admin_stat_list'),
    path('stats/<int:pk>/', views.CompanyStatAdminView.as_view(), name='admin_stat_detail'),
    path('seo/', views.SEOMetadataAdminView.as_view(), name='admin_seo_list'),
    path('seo/<int:pk>/', views.SEOMetadataAdminView.as_view(), name='admin_seo_detail'),

    # Services & Categories
    path('categories/', views.ServiceCategoryAdminView.as_view(), name='admin_category_list'),
    path('categories/reorder/', views.ServiceCategoryReorderView.as_view(), name='admin_category_reorder'),
    path('categories/<int:pk>/', views.ServiceCategoryAdminView.as_view(), name='admin_category_detail'),
    path('services/', views.ServiceAdminView.as_view(), name='admin_service_list'),
    path('services/<int:pk>/', views.ServiceAdminView.as_view(), name='admin_service_detail'),
    path('services/<int:pk>/toggle-featured/', views.ServiceToggleFeaturedView.as_view(), name='admin_service_toggle_featured'),

    # Hero, FAQ, Notices, Offers, Testimonials, Team, Gallery, Branches
    path('hero-slides/', views.HeroSlideAdminView.as_view(), name='admin_hero_list'),
    path('hero-slides/<int:pk>/', views.HeroSlideAdminView.as_view(), name='admin_hero_detail'),
    path('faqs/', views.FAQAdminView.as_view(), name='admin_faq_list'),
    path('faqs/<int:pk>/', views.FAQAdminView.as_view(), name='admin_faq_detail'),
    path('notices/', views.NoticeAdminView.as_view(), name='admin_notice_list'),
    path('notices/<int:pk>/', views.NoticeAdminView.as_view(), name='admin_notice_detail'),
    path('offers/', views.OfferAdminView.as_view(), name='admin_offer_list'),
    path('offers/<int:pk>/', views.OfferAdminView.as_view(), name='admin_offer_detail'),
    path('testimonials/', views.TestimonialAdminView.as_view(), name='admin_testimonial_list'),
    path('testimonials/<int:pk>/', views.TestimonialAdminView.as_view(), name='admin_testimonial_detail'),
    path('team/', views.TeamMemberAdminView.as_view(), name='admin_team_list'),
    path('team/<int:pk>/', views.TeamMemberAdminView.as_view(), name='admin_team_detail'),
    path('gallery/', views.GalleryItemAdminView.as_view(), name='admin_gallery_list'),
    path('gallery/<int:pk>/', views.GalleryItemAdminView.as_view(), name='admin_gallery_detail'),
    path('branches/', views.BranchAdminView.as_view(), name='admin_branch_list'),
    path('branches/<int:pk>/', views.BranchAdminView.as_view(), name='admin_branch_detail'),

    # Customer Inquiries
    path('inquiries/', views.InquiryAdminView.as_view(), name='admin_inquiry_list'),
    path('inquiries/export/', views.InquiryExportCSVView.as_view(), name='admin_inquiry_export'),
    path('inquiries/<int:pk>/', views.InquiryAdminView.as_view(), name='admin_inquiry_detail'),

    # Super Admin HR & Certificates
    path('employees/', views.EmployeeAdminView.as_view(), name='admin_employee_list'),
    path('employees/<int:pk>/', views.EmployeeAdminView.as_view(), name='admin_employee_detail'),
    path('interns/', views.InternAdminView.as_view(), name='admin_intern_list'),
    path('interns/<int:pk>/', views.InternAdminView.as_view(), name='admin_intern_detail'),
    path('candidate-documents/', views.CandidateDocumentListCreateView.as_view(), name='admin_candidate_document_list'),
    path('candidate-documents/<int:pk>/', views.CandidateDocumentDetailView.as_view(), name='admin_candidate_document_detail'),
    path('candidate-documents/<int:pk>/download/', views.CandidateDocumentDownloadView.as_view(), name='admin_candidate_document_download'),
    path('certificates/', views.CertificateAdminView.as_view(), name='admin_certificate_list'),
    path('certificates/issue/', views.CertificateIssueAPIView.as_view(), name='admin_certificate_issue'),
    path('certificates/<int:pk>/', views.CertificateAdminView.as_view(), name='admin_certificate_detail'),
    path('certificates/<int:pk>/revoke/', views.CertificateRevokeAPIView.as_view(), name='admin_certificate_revoke'),
    path('certificates/<int:pk>/preview/', views.AdminCertificatePreviewAPIView.as_view(), name='admin_certificate_preview'),
    path('letters/', views.CandidateLetterAdminView.as_view(), name='admin_letter_list'),
    path('letters/letterhead/', views.AdminLetterheadSVGView.as_view(), name='admin_letterhead_svg'),
    path('letters/<int:pk>/', views.CandidateLetterAdminView.as_view(), name='admin_letter_detail'),

    # Users, Roles, Approvals, Audit Logs, Read-only Tracking
    path('users/', views.AdminUserManagementView.as_view(), name='admin_user_list'),
    path('users/<int:pk>/', views.AdminUserManagementView.as_view(), name='admin_user_detail'),
    path('permission-requests/', views.PermissionChangeRequestView.as_view(), name='admin_perm_request_list'),
    path('permission-requests/<int:pk>/<str:decision>/', views.PermissionChangeDecisionView.as_view(), name='admin_perm_request_decision'),
    path('approvals/', views.ApprovalRequestListView.as_view(), name='admin_approval_list'),
    path('approvals/<int:pk>/<str:decision>/', views.ApprovalRequestDecisionView.as_view(), name='admin_approval_decision'),
    path('audit-logs/', views.AdminAuditLogListView.as_view(), name='admin_audit_log_list'),
    path('tracking/applications/', views.TrackingReadOnlyApplicationsView.as_view(), name='admin_tracking_applications'),
    path('tracking/lockouts/', views.TrackingLockoutAdminView.as_view(), name='admin_tracking_lockouts'),

    # UPAY Tools Portal (tools.upayservices.com) Management
    path('tools/', views.AdminPortalToolView.as_view(), name='admin_portal_tool_list'),
    path('tools/<int:pk>/', views.AdminPortalToolView.as_view(), name='admin_portal_tool_detail'),
    path('tools-users/', views.AdminToolsUserView.as_view(), name='admin_tools_user_list'),
    path('tools-users/<int:pk>/', views.AdminToolsUserView.as_view(), name='admin_tools_user_detail'),
    path('tools-logs/', views.AdminToolsAccessLogView.as_view(), name='admin_tools_access_log_list'),
]
