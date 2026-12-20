import html
import logging
import secrets
import threading
from django.conf import settings
from django.db.models import Count, Q

try:
    import resend
except ImportError:  # pragma: no cover
    resend = None
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .captcha import generate_captcha, validate_captcha
from .certificate_template import ALLOWED_PUBLIC_CATEGORIES, render_certificate_svg
from .context_processors import get_active_site_config
from .renderers import SVGRenderer
from .views import public_base_url
from .models import (
    Branch,
    CertificateRecord,
    CompanyStat,
    FAQ,
    GalleryItem,
    HeroSlide,
    Inquiry,
    NoticeAnnouncement,
    OfferPromotion,
    RegistrationCertification,
    Service,
    ServiceCategory,
    TeamMember,
    Testimonial,
)
from .serializers import (
    BranchSerializer,
    CertificateVerifySerializer,
    CompanyStatSerializer,
    FAQSerializer,
    GalleryItemSerializer,
    HeroSlideSerializer,
    InquiryCreateSerializer,
    NoticeAnnouncementSerializer,
    OfferPromotionSerializer,
    RegistrationCertificationSerializer,
    ServiceCategorySerializer,
    ServiceSerializer,
    SiteConfigSerializer,
    TeamMemberSerializer,
    TestimonialSerializer,
)

logger = logging.getLogger(__name__)


def _active_unexpired_q():
    now = timezone.now()
    return Q(is_active=True) & (Q(expires_at__isnull=True) | Q(expires_at__gt=now))


def send_inquiry_notification_email(
    *,
    inquiry_id: int,
    reference_id: str,
    full_name: str,
    mobile_number: str,
    service_name: str,
    message_text: str,
    customer_email: str = '',
) -> bool:
    """Send contact inquiry alert email via Resend SDK without exposing credentials."""
    recipients = [e for e in getattr(settings, 'INQUIRY_NOTIFICATION_EMAILS', []) if e]
    api_key = getattr(settings, 'RESEND_API_KEY', '') or ''
    from_email = getattr(settings, 'RESEND_FROM_EMAIL', '') or 'UPAY SERVICES <noreply@upayservices.com>'

    if not recipients:
        logger.info('Skipping inquiry alert for %s: INQUIRY_NOTIFICATION_EMAILS is empty.', reference_id)
        return False
    if not api_key or resend is None:
        logger.warning('Skipping inquiry alert for %s: Resend is not configured.', reference_id)
        return False

    resend.api_key = api_key
    safe_ref = html.escape(str(reference_id or ''))
    safe_name = html.escape(str(full_name or ''))
    safe_mobile = html.escape(str(mobile_number or ''))
    safe_email = html.escape(str(customer_email or 'Not provided'))
    safe_service = html.escape(str(service_name or 'General'))
    safe_msg = html.escape(str(message_text or '')).replace('\n', '<br>')

    html_body = f"""
    <div style="font-family: Inter, Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 24px; background: #faf8ff; color: #131b2e;">
      <div style="background: #ffffff; border-radius: 12px; padding: 24px; border: 1px solid #e2e8f0;">
        <h2 style="color: #00356d; margin: 0 0 12px;">New Website Inquiry: {safe_ref}</h2>
        <p style="font-size: 14px; color: #424751; margin: 0 0 16px;">A visitor submitted the public website contact form.</p>
        <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
          <tr><td style="padding: 6px 0; color: #64748b; width: 150px;"><strong>Reference ID</strong></td><td style="padding: 6px 0;">{safe_ref}</td></tr>
          <tr><td style="padding: 6px 0; color: #64748b;"><strong>Full Name</strong></td><td style="padding: 6px 0;">{safe_name}</td></tr>
          <tr><td style="padding: 6px 0; color: #64748b;"><strong>Mobile Number</strong></td><td style="padding: 6px 0;">{safe_mobile}</td></tr>
          <tr><td style="padding: 6px 0; color: #64748b;"><strong>Email</strong></td><td style="padding: 6px 0;">{safe_email}</td></tr>
          <tr><td style="padding: 6px 0; color: #64748b;"><strong>Service Category</strong></td><td style="padding: 6px 0;">{safe_service}</td></tr>
        </table>
        <div style="margin-top: 16px; padding: 14px; background: #f8fafc; border-radius: 8px; border: 1px solid #e2e8f0;">
          <div style="font-size: 12px; font-weight: 700; color: #475569; margin-bottom: 6px;">MESSAGE</div>
          <div style="font-size: 14px; line-height: 1.6; color: #0f172a;">{safe_msg}</div>
        </div>
      </div>
    </div>
    """
    plain_text = (
        f'Reference: {reference_id}\n'
        f'Name: {full_name}\n'
        f'Mobile: {mobile_number}\n'
        f'Email: {customer_email or "Not provided"}\n'
        f'Service Category: {service_name}\n\n'
        f'Message:\n{message_text}\n'
    )

    payload = {
        'from': from_email,
        'to': recipients,
        'subject': f'[UPAY SERVICES] New Inquiry {reference_id}',
        'html': html_body,
        'text': plain_text,
    }
    if customer_email:
        payload['reply_to'] = customer_email

    resend.Emails.send(payload)
    Inquiry.objects.filter(id=inquiry_id).update(notification_sent=True)
    return True


def _dispatch_inquiry_email_async(
    inquiry_id,
    reference_id,
    full_name,
    mobile_number,
    service_name,
    message_text,
    customer_email='',
):
    recipients = [e for e in getattr(settings, 'INQUIRY_NOTIFICATION_EMAILS', []) if e]
    if not recipients:
        return

    def _worker():
        try:
            send_inquiry_notification_email(
                inquiry_id=inquiry_id,
                reference_id=reference_id,
                full_name=full_name,
                mobile_number=mobile_number,
                service_name=service_name,
                message_text=message_text,
                customer_email=customer_email,
            )
        except Exception as exc:
            logger.warning('Failed to send inquiry notification email for %s (%s)', reference_id, exc.__class__.__name__)

    threading.Thread(target=_worker, daemon=True).start()


class SiteConfigAPIView(APIView):
    def get(self, request):
        config = get_active_site_config()
        if not config:
            return Response({'ok': True, 'data': None})
        return Response({'ok': True, 'data': SiteConfigSerializer(config).data})


class HomePageDataAPIView(APIView):
    def get(self, request):
        slides = HeroSlide.objects.filter(is_active=True)[:5]
        categories = ServiceCategory.objects.filter(is_active=True).annotate(
            service_count=Count('services', filter=Q(services__is_active=True))
        )
        featured_services = Service.objects.filter(
            is_active=True,
            is_featured=True,
            category__is_active=True,
        ).select_related('category')[:6]
        notices = NoticeAnnouncement.objects.filter(_active_unexpired_q())[:6]
        offers = OfferPromotion.objects.filter(_active_unexpired_q())[:6]
        testimonials = Testimonial.objects.filter(is_active=True, has_consent=True)[:6]
        faqs = FAQ.objects.filter(is_active=True, page_scope__in=['home', 'both'])

        return Response({
            'ok': True,
            'hero_slides': HeroSlideSerializer(slides, many=True).data,
            'categories': ServiceCategorySerializer(categories, many=True).data,
            'featured_services': ServiceSerializer(featured_services, many=True).data,
            'notices': NoticeAnnouncementSerializer(notices, many=True).data,
            'offers': OfferPromotionSerializer(offers, many=True).data,
            'testimonials': TestimonialSerializer(testimonials, many=True).data,
            'faqs': FAQSerializer(faqs, many=True).data,
        })


class AboutPageDataAPIView(APIView):
    def get(self, request):
        team = TeamMember.objects.filter(is_active=True, has_publish_consent=True)
        registrations = RegistrationCertification.objects.filter(is_active=True, is_public_approved=True)
        stats = CompanyStat.objects.filter(is_active=True, is_verified=True)
        gallery = GalleryItem.objects.filter(is_active=True)

        return Response({
            'ok': True,
            'team': TeamMemberSerializer(team, many=True).data,
            'registrations': RegistrationCertificationSerializer(registrations, many=True).data,
            'stats': CompanyStatSerializer(stats, many=True).data,
            'gallery': GalleryItemSerializer(gallery, many=True).data,
        })


class ServiceCatalogAPIView(APIView):
    def get(self, request):
        category_slug = request.query_params.get('category', '').strip()
        query = request.query_params.get('q', '').strip()

        categories = ServiceCategory.objects.filter(is_active=True).annotate(
            service_count=Count('services', filter=Q(services__is_active=True))
        )
        services_qs = Service.objects.filter(
            is_active=True,
            category__is_active=True,
        ).select_related('category')

        if category_slug and category_slug != 'all':
            services_qs = services_qs.filter(category__slug=category_slug)
        if query:
            services_qs = services_qs.filter(
                Q(name__icontains=query) | Q(short_description__icontains=query)
            )

        return Response({
            'ok': True,
            'categories': ServiceCategorySerializer(categories, many=True).data,
            'services': ServiceSerializer(services_qs, many=True).data,
        })


class BranchListAPIView(APIView):
    def get(self, request):
        branches = Branch.objects.filter(is_active=True)
        faqs = FAQ.objects.filter(is_active=True, page_scope__in=['contact', 'both'])
        return Response({
            'ok': True,
            'branches': BranchSerializer(branches, many=True).data,
            'faqs': FAQSerializer(faqs, many=True).data,
        })


class CaptchaAPIView(APIView):
    renderer_classes = [JSONRenderer, SVGRenderer]

    def get(self, request):
        _, svg_markup = generate_captcha(request)
        if request.query_params.get('format') == 'svg':
            return HttpResponse(svg_markup, content_type='image/svg+xml')
        return Response({'ok': True, 'svg': svg_markup})


class InquiryCreateAPIView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'inquiry'

    def post(self, request):
        serializer = InquiryCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    'ok': False,
                    'message': 'We could not submit your inquiry. Please check the information and try again.',
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        if not validate_captcha(request, data['captcha_code']):
            return Response(
                {
                    'ok': False,
                    'message': 'Invalid or expired security code. Please refresh the code and try again.',
                    'errors': {'captcha_code': ['Invalid or expired security code.']},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        category = ServiceCategory.objects.filter(id=data['service_category_id'], is_active=True).first()
        if not category:
            return Response(
                {
                    'ok': False,
                    'message': 'Please select a valid service category.',
                    'errors': {'service_category_id': ['Selected service category is unavailable.']},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        date_part = timezone.localdate().strftime('%Y%m%d')
        ref_id = f"UPAY-INQ-{date_part}-{secrets.token_hex(3).upper()}"
        client_ip = request.META.get('REMOTE_ADDR')

        inquiry = Inquiry.objects.create(
            reference_id=ref_id,
            full_name=data['full_name'],
            mobile_number=data['mobile_number'],
            email=data.get('email', ''),
            service_category=category,
            service_name_snapshot=category.name,
            message=data['message'],
            privacy_consent=True,
            client_ip=client_ip,
        )

        _dispatch_inquiry_email_async(
            inquiry.id,
            inquiry.reference_id,
            inquiry.full_name,
            inquiry.mobile_number,
            category.name,
            inquiry.message,
            inquiry.email,
        )

        return Response(
            {
                'ok': True,
                'reference_id': inquiry.reference_id,
                'message': 'Thank you for contacting UPAY SERVICES. Your inquiry has been submitted successfully. Our team will contact you using the details provided.',
            },
            status=status.HTTP_201_CREATED,
        )


class CertificateVerifyAPIView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'tracking'

    def get(self, request):
        cert_no = request.query_params.get('number', '').strip().upper()
        if not cert_no:
            return Response(
                {'ok': False, 'message': 'Please enter a certificate number.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        record = CertificateRecord.objects.filter(
            certificate_number=cert_no,
            category__in=ALLOWED_PUBLIC_CATEGORIES,
            is_public_verifiable=True,
        ).first()
        if not record:
            return Response(
                {'ok': False, 'message': 'No matching certificate record found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({'ok': True, 'certificate': CertificateVerifySerializer(record).data})


def _svg_no_cache_response(svg_markup: str) -> HttpResponse:
    response = HttpResponse(svg_markup, content_type='image/svg+xml; charset=utf-8')
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'"
    return response


class CertificatePreviewAPIView(APIView):
    renderer_classes = [SVGRenderer, JSONRenderer]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'tracking'

    def get(self, request):
        cert_no = request.query_params.get('number', '').strip().upper()
        if not cert_no:
            return Response(
                {'ok': False, 'message': 'Please enter a certificate number.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        record = CertificateRecord.objects.filter(
            certificate_number=cert_no,
            category__in=ALLOWED_PUBLIC_CATEGORIES,
            is_public_verifiable=True,
        ).first()
        if not record:
            return Response(
                {'ok': False, 'message': 'No matching verifiable certificate found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if record.status != 'valid':
            return Response(
                {'ok': False, 'message': 'Revoked certificates cannot be previewed or downloaded.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        svg_markup = render_certificate_svg(record, base_url=public_base_url(request))
        return _svg_no_cache_response(svg_markup)
