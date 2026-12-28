import json
import re
from pathlib import Path
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .captcha import generate_captcha
from .context_processors import get_active_site_config
from .middleware import render_http_error
from .models import LegalPolicy, SEOMetadata, Service

CUSTOM_SERVICES_TEMPLATE_DIR = Path(settings.BASE_DIR) / 'website' / 'templates' / 'website' / 'services'
SAFE_SERVICE_SLUG_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')


def _get_custom_service_template(slug: str) -> str | None:
    """Return relative template path if a dedicated `<slug>.html` exists safely."""
    clean_slug = (slug or '').strip()
    if not SAFE_SERVICE_SLUG_RE.match(clean_slug):
        return None
    base_dir = CUSTOM_SERVICES_TEMPLATE_DIR.resolve()
    candidate = (base_dir / f'{clean_slug}.html').resolve()
    if candidate.parent != base_dir or not candidate.is_file():
        return None
    return f'website/services/{clean_slug}.html'


def public_base_url(request) -> str:
    """Use configured production domain when DEBUG=False, or request origin locally."""
    if not settings.DEBUG:
        return getattr(settings, 'PUBLIC_WEBSITE_URL', 'https://upayservices.com').rstrip('/')
    return request.build_absolute_uri('/').rstrip('/')


def build_seo_context(page_key: str, default_title: str, default_desc: str, request, *, default_robots: str = 'index, follow'):
    seo = SEOMetadata.objects.filter(page_key=page_key).first()
    base = public_base_url(request)
    default_canonical = f'{base}{request.path}'
    canonical = seo.canonical_url if (seo and seo.canonical_url) else default_canonical
    if not settings.DEBUG and (canonical.startswith('http://127.0.0.1') or canonical.startswith('http://localhost')):
        canonical = default_canonical

    og_image_url = f"{base}{static('branding/favicon_light/android-chrome-512x512.png')}"
    return {
        'meta_title': seo.meta_title if seo else default_title,
        'meta_description': seo.meta_description if seo else default_desc,
        'canonical_url': canonical,
        'robots_directive': seo.robots_directive if seo else default_robots,
        'og_image_url': og_image_url,
    }


def _organization_schema(request) -> dict:
    cfg = get_active_site_config()
    base = public_base_url(request)
    org = {
        '@type': 'Organization',
        'name': cfg.brand_name if cfg and cfg.brand_name else 'UPAY SERVICES',
        'url': f'{base}/',
        'email': (cfg.official_email if cfg and cfg.official_email else 'care@upayservices.com'),
    }
    if cfg and cfg.primary_phone:
        org['telephone'] = cfg.primary_phone
    if cfg and cfg.office_address:
        org['address'] = {
            '@type': 'PostalAddress',
            'streetAddress': cfg.office_address,
            'addressCountry': 'IN',
        }
    return org


def home_view(request):
    seo = build_seo_context(
        'home',
        'UPAY SERVICES | Document & Online Services',
        'UPAY SERVICES helps people with online forms, government documents, certificates, bill payments, banking and digital services.',
        request,
    )
    base = public_base_url(request)
    org = _organization_schema(request)
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@graph': [
            org,
            {
                '@type': 'WebSite',
                'name': org['name'],
                'url': f'{base}/',
            },
        ],
    })
    return render(
        request,
        'website/home.html',
        {'page_key': 'home', 'active_nav': 'home', 'seo': seo, 'json_ld': json_ld},
    )


def about_view(request):
    seo = build_seo_context(
        'about',
        'About Us | UPAY SERVICES',
        'Learn about UPAY SERVICES, our mission, values, statutory registration details, and how we support digital and documentation services.',
        request,
    )
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@type': 'AboutPage',
        'name': seo['meta_title'],
        'description': seo['meta_description'],
        'url': seo['canonical_url'],
        'mainEntity': _organization_schema(request),
    })
    return render(
        request,
        'website/about.html',
        {'page_key': 'about', 'active_nav': 'about', 'seo': seo, 'json_ld': json_ld},
    )


def services_view(request):
    seo = build_seo_context(
        'services',
        'Our Services | UPAY SERVICES',
        'Explore online and government document assistance, utility bill payments, banking, and business registration services at UPAY SERVICES.',
        request,
    )
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@type': 'CollectionPage',
        'name': seo['meta_title'],
        'description': seo['meta_description'],
        'url': seo['canonical_url'],
        'about': {
            '@type': 'Service',
            'name': 'Digital & Documentation Assistance Services',
            'provider': _organization_schema(request),
            'areaServed': {'@type': 'Country', 'name': 'India'},
        },
    })
    return render(
        request,
        'website/services.html',
        {'page_key': 'services', 'active_nav': 'services', 'seo': seo, 'json_ld': json_ld},
    )


def service_detail_view(request, slug):
    service = get_object_or_404(
        Service.objects.select_related('category'),
        slug=slug,
        is_active=True,
        category__is_active=True,
    )
    seo = build_seo_context(
        f'service_{service.slug}',
        f'{service.name} | UPAY SERVICES',
        service.short_description[:160],
        request,
    )
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@type': 'Service',
        'name': service.name,
        'description': service.short_description[:300],
        'serviceType': service.category.name,
        'url': seo['canonical_url'],
        'provider': _organization_schema(request),
        'areaServed': {'@type': 'Country', 'name': 'India'},
    })
    template_name = _get_custom_service_template(service.slug) or 'website/service_detail.html'
    return render(
        request,
        template_name,
        {'page_key': 'service_detail', 'active_nav': 'services', 'service': service, 'seo': seo, 'json_ld': json_ld},
    )


def contact_view(request):
    seo = build_seo_context(
        'contact',
        'Contact Us | UPAY SERVICES',
        'Contact UPAY SERVICES for service assistance, application support, branch details, or submit an online inquiry.',
        request,
    )
    cfg = get_active_site_config()
    contact_point = {
        '@type': 'ContactPoint',
        'contactType': 'customer support',
        'email': (cfg.official_email if cfg and cfg.official_email else 'care@upayservices.com'),
    }
    if cfg and cfg.primary_phone:
        contact_point['telephone'] = cfg.primary_phone
    org = _organization_schema(request)
    org['contactPoint'] = [contact_point]
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@type': 'ContactPage',
        'name': seo['meta_title'],
        'description': seo['meta_description'],
        'url': seo['canonical_url'],
        'mainEntity': org,
    })
    _, captcha_svg = generate_captcha(request)
    return render(
        request,
        'website/contact.html',
        {'page_key': 'contact', 'active_nav': 'contact', 'seo': seo, 'json_ld': json_ld, 'captcha_svg': captcha_svg},
    )


def verify_certificate_view(request):
    seo = build_seo_context(
        'verify_certificate',
        'Verify Certificate | UPAY SERVICES',
        'Verify an official UPAY SERVICES certificate using its certificate number and download valid published credentials.',
        request,
    )
    return render(
        request,
        'website/verify_certificate.html',
        {'page_key': 'verify_certificate', 'active_nav': 'verify_certificate', 'seo': seo},
    )


def legal_policy_view(request, slug):
    policy = LegalPolicy.objects.filter(slug=slug, is_approved=True, is_published=True).first()
    titles = dict(LegalPolicy.SLUG_CHOICES)
    title = policy.title if policy else titles.get(slug, 'Legal Information')
    seo = build_seo_context(
        f'legal_{slug}',
        f'{title} | UPAY SERVICES',
        f'{title} for UPAY SERVICES.',
        request,
        default_robots='index, follow' if policy else 'noindex, follow',
    )
    if not policy:
        seo['robots_directive'] = 'noindex, follow'
    return render(
        request,
        'website/legal_policy.html',
        {'page_key': f'legal_{slug}', 'policy': policy, 'policy_title': title, 'seo': seo},
    )


def robots_txt_view(request):
    base = public_base_url(request)
    sitemap_url = f"{base}{reverse('sitemap_xml')}"
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        'Disallow: /api/',
        'Disallow: /errors/',
        'Disallow: /track/verify/',
        'Disallow: /track/status/',
        'Disallow: /track/lockout/',
        'Disallow: /track/no-record/',
        f'Sitemap: {sitemap_url}',
    ]
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain')


def sitemap_xml_view(request):
    base = public_base_url(request)
    static_paths = ['/', '/about/', '/services/', '/contact/', '/track/', '/verify-certificate/']
    urls = []
    today = timezone.localdate().isoformat()
    for p in static_paths:
        urls.append(f'<url><loc>{base}{p}</loc><lastmod>{today}</lastmod></url>')
    for svc in Service.objects.filter(is_active=True, category__is_active=True):
        loc = f"{base}{reverse('service_detail', args=[svc.slug])}"
        urls.append(f'<url><loc>{loc}</loc><lastmod>{svc.updated_at.date().isoformat()}</lastmod></url>')
    legal_route_map = {
        'privacy-policy': 'privacy_policy',
        'terms': 'terms',
        'disclaimer': 'disclaimer',
        'cookie-policy': 'cookie_policy',
        'refund-policy': 'refund_policy',
    }
    for pol in LegalPolicy.objects.filter(is_approved=True, is_published=True).order_by('id'):
        route_name = legal_route_map.get(pol.slug)
        if route_name:
            loc = f"{base}{reverse(route_name)}"
            urls.append(f'<url><loc>{loc}</loc><lastmod>{pol.updated_at.date().isoformat()}</lastmod></url>')

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(urls)
        + '\n</urlset>'
    )
    return HttpResponse(xml, content_type='application/xml')


def error_400_view(request, exception=None):
    return render_http_error(request, 400)


def error_403_view(request, exception=None):
    return render_http_error(request, 403)


def error_404_view(request, exception=None):
    return render_http_error(request, 404)


def error_500_view(request):
    return render_http_error(request, 500)


def error_by_code_view(request, code):
    """Explicit route for verifying/previewing any of the 11 HTTP status error pages with its real HTTP code."""
    return render_http_error(request, code)


def healthz_view(request):
    """Minimal liveness probe endpoint for container healthchecks."""
    resp = HttpResponse('ok\n', content_type='text/plain')
    resp['Cache-Control'] = 'no-store'
    resp['X-Robots-Tag'] = 'noindex, nofollow'
    return resp
