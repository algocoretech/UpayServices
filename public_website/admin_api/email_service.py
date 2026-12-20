import logging
from django.conf import settings

try:
    import resend
except ImportError:  # pragma: no cover
    resend = None

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


def send_device_verification_email(*, to_email: str, full_name: str, verify_url: str, expiry_minutes: int):
    api_key = getattr(settings, 'RESEND_API_KEY', '') or ''
    from_email = getattr(settings, 'RESEND_FROM_EMAIL', '') or 'UPAY SERVICES <noreply@upayservices.com>'
    if not api_key or resend is None:
        raise EmailDeliveryError('Resend email service is not configured.')

    resend.api_key = api_key
    safe_name = full_name or 'Administrator'

    html_body = f"""
    <div style="font-family: Inter, Arial, sans-serif; max-width: 560px; margin: 0 auto; padding: 24px; background: #faf8ff; color: #131b2e;">
      <div style="background: #ffffff; border-radius: 12px; padding: 28px; border: 1px solid #e2e8f0;">
        <h2 style="color: #00356d; margin: 0 0 12px;">Verify Your Admin Panel Login</h2>
        <p style="font-size: 14px; line-height: 1.6; color: #424751;">
          Hello {safe_name},
        </p>
        <p style="font-size: 14px; line-height: 1.6; color: #424751;">
          A sign-in attempt to the <strong>UPAY SERVICES Admin Panel</strong> requires device verification.
          Click the button below to verify this browser and register it as a trusted device for {getattr(settings, 'DEVICE_TRUST_DAYS', 7)} days.
        </p>
        <div style="margin: 24px 0;">
          <a href="{verify_url}" style="display: inline-block; background: #014b96; color: #ffffff; text-decoration: none; font-weight: 600; font-size: 14px; padding: 12px 22px; border-radius: 8px;">
            Verify &amp; Trust This Device
          </a>
        </div>
        <p style="font-size: 12px; color: #737782; line-height: 1.5;">
          This single-use link expires in <strong>{expiry_minutes} minutes</strong>.
          For your security, open the link in the same browser where you started signing in.
          If you did not attempt to sign in, you can safely ignore this email and reset your password.
        </p>
      </div>
    </div>
    """

    try:
        resend.Emails.send({
            'from': from_email,
            'to': [to_email],
            'subject': 'UPAY SERVICES Admin Panel — Verify Your Device',
            'html': html_body,
        })
    except Exception as exc:
        logger.warning('Resend verification email delivery failed: %s', exc.__class__.__name__)
        raise EmailDeliveryError('Failed to send verification email via Resend.') from exc
