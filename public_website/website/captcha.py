import secrets
import string
from datetime import timedelta
from django.utils import timezone


CAPTCHA_SESSION_KEY = 'upay_inquiry_captcha'
CAPTCHA_TTL_SECONDS = 300
CAPTCHA_ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'


def generate_captcha(request):
    """Generate a random 5-character CAPTCHA, store it server-side in session, and return SVG markup."""
    code = ''.join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(5))
    expires_at = (timezone.now() + timedelta(seconds=CAPTCHA_TTL_SECONDS)).isoformat()
    request.session[CAPTCHA_SESSION_KEY] = {
        'code': code,
        'expires_at': expires_at,
    }
    request.session.modified = True
    return code, build_captcha_svg(code)


def validate_captcha(request, submitted_code):
    """Validate and immediately consume the session CAPTCHA (one-time use)."""
    record = request.session.pop(CAPTCHA_SESSION_KEY, None)
    request.session.modified = True
    if not record or not submitted_code:
        return False
    try:
        expires_at = timezone.datetime.fromisoformat(record['expires_at'])
    except (KeyError, ValueError):
        return False
    if timezone.now() > expires_at:
        return False
    return secrets.compare_digest(
        submitted_code.strip().upper(),
        record.get('code', '').upper(),
    )


def build_captcha_svg(code):
    """Render an inline SVG CAPTCHA with subtle noise lines and rotated glyphs."""
    chars_svg = []
    x_positions = [18, 46, 74, 102, 130]
    for idx, ch in enumerate(code):
        x = x_positions[idx]
        y = 28 + (secrets.randbelow(7) - 3)
        rot = secrets.randbelow(21) - 10
        chars_svg.append(
            f'<text x="{x}" y="{y}" font-family="Inter, monospace" font-size="22" '
            f'font-weight="700" fill="#014B96" transform="rotate({rot} {x} {y})">{ch}</text>'
        )

    lines_svg = []
    for _ in range(4):
        x1 = secrets.randbelow(40)
        y1 = secrets.randbelow(42) + 2
        x2 = 120 + secrets.randbelow(40)
        y2 = secrets.randbelow(42) + 2
        lines_svg.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="#7BA1C8" stroke-width="1.2" opacity="0.65" />'
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 164 44" '
        'width="164" height="44" role="img" aria-label="Security verification code">'
        '<rect width="164" height="44" rx="6" fill="#F1F5F9" />'
        + ''.join(lines_svg)
        + ''.join(chars_svg)
        + '</svg>'
    )
