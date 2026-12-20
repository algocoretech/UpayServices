from django.urls import path, re_path

from . import internal_api, views

app_name = 'portal'

urlpatterns = [
    path('', views.tools_login_view, name='home'),
    path('login/', views.tools_login_view, name='login'),
    path('login', views.tools_login_view, name='login_noslash'),
    path('dashboard/', views.tools_dashboard_view, name='dashboard'),
    path('dashboard', views.tools_dashboard_view, name='dashboard_noslash'),
    path('t/<slug:slug>/', views.tool_detail_view, name='tool_detail'),
    re_path(r'^(?P<legacy_name>service-[a-z0-9-]+)\.html$', views.legacy_tool_html_view, name='legacy_tool_html'),
    path('sandbox/<slug:slug>/<str:token>/<path:asset_path>', views.tool_sandbox_asset_view, name='tool_sandbox_asset'),
    path('assets/logo_light.svg', views.tools_logo_view, name='logo'),
    path('assets/logo_light_icon.svg', views.tools_logo_icon_view, name='logo_icon'),
    path('assets/favicon/<str:filename>', views.tools_favicon_asset_view, name='favicon_asset'),
    path('loho.png', views.tools_logo_view, name='legacy_logo'),
    path('robots.txt', views.tools_robots_txt_view, name='robots_txt'),
    path('healthz', views.tools_healthz_view, name='healthz'),
    path('auth/login', views.tools_login_api, name='auth_login'),
    path('auth/logout', views.tools_logout_api, name='auth_logout'),
    path('auth/resend-verification', views.tools_resend_verification_api, name='auth_resend_verification'),
    path('auth/forgot-password', views.tools_forgot_password_api, name='auth_forgot_password'),
    path('auth/change-password', views.tools_change_password_api, name='auth_change_password'),

    # Internal Server-to-Server API for public_website Admin Panel proxy
    path('internal/api/users/', internal_api.InternalToolsUserAPIView.as_view(), name='internal_users_list'),
    path('internal/api/users/<int:pk>/', internal_api.InternalToolsUserAPIView.as_view(), name='internal_users_detail'),
    path('internal/api/tools/', internal_api.InternalPortalToolAPIView.as_view(), name='internal_tools_list'),
    path('internal/api/tools/<int:pk>/', internal_api.InternalPortalToolAPIView.as_view(), name='internal_tools_detail'),
    path('internal/api/logs/', internal_api.InternalToolsLogsAPIView.as_view(), name='internal_logs_list'),
]
