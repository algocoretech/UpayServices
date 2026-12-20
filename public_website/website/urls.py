from django.urls import path
from . import api_views, views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('about/', views.about_view, name='about'),
    path('services/', views.services_view, name='services'),
    path('services/<slug:slug>/', views.service_detail_view, name='service_detail'),
    path('contact/', views.contact_view, name='contact'),
    path('verify-certificate/', views.verify_certificate_view, name='verify_certificate'),

    # Legal pages (render approved policies only; pending notice when draft)
    path('privacy-policy/', views.legal_policy_view, {'slug': 'privacy-policy'}, name='privacy_policy'),
    path('terms/', views.legal_policy_view, {'slug': 'terms'}, name='terms'),
    path('disclaimer/', views.legal_policy_view, {'slug': 'disclaimer'}, name='disclaimer'),
    path('cookie-policy/', views.legal_policy_view, {'slug': 'cookie-policy'}, name='cookie_policy'),
    path('refund-policy/', views.legal_policy_view, {'slug': 'refund-policy'}, name='refund_policy'),

    # SEO
    path('robots.txt', views.robots_txt_view, name='robots_txt'),
    path('sitemap.xml', views.sitemap_xml_view, name='sitemap_xml'),

    # Custom HTTP error endpoints returning real status codes
    path('errors/<int:code>/', views.error_by_code_view, name='error_by_code'),
    path('healthz', views.healthz_view, name='healthz'),

    # Public DRF APIs
    path('api/site-config/', api_views.SiteConfigAPIView.as_view(), name='api_site_config'),
    path('api/home/', api_views.HomePageDataAPIView.as_view(), name='api_home'),
    path('api/about/', api_views.AboutPageDataAPIView.as_view(), name='api_about'),
    path('api/services/', api_views.ServiceCatalogAPIView.as_view(), name='api_services'),
    path('api/branches/', api_views.BranchListAPIView.as_view(), name='api_branches'),
    path('api/captcha/', api_views.CaptchaAPIView.as_view(), name='api_captcha'),
    path('api/inquiries/', api_views.InquiryCreateAPIView.as_view(), name='api_inquiries'),
    path('api/certificates/verify/', api_views.CertificateVerifyAPIView.as_view(), name='api_certificate_verify'),
    path('api/certificates/preview/', api_views.CertificatePreviewAPIView.as_view(), name='api_certificate_preview'),
]
