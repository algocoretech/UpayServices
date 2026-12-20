"""Dynamic in-memory Certificate SVG Renderer built from public_website/assets/Certificate.svg.

HOW TO REPLACE THE CERTIFICATE TEMPLATE LATER:
1. Replace `public_website/assets/Certificate.svg` with your updated SVG design (preserving exact
   filename casing `Certificate.svg`).
2. Keep the standard Figma IDs OR provide placeholder tokens `{recipient_name}`, `{body_lines}`,
   `{certificate_title}`, `{certificate_subtitle}`, `{certificate_number}`, `{issue_date_upper}`,
   `{qr_code_svg}` cleanly inside the SVG.

Nothing is written to disk, database fields, `media/`, or Cloudinary. Every preview/download
generates fresh SVG markup dynamically in memory from immutable `CertificateRecord` fields.
"""
import io
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

import qrcode
import qrcode.image.svg
from django.conf import settings

ALLOWED_PUBLIC_CATEGORIES = {'intern', 'employee', 'experience'}

CATEGORY_TITLES = {
    'intern': ('INTERNSHIP CERTIFICATE', 'CERTIFICATE OF COMPLETION'),
    'employee': ('EMPLOYEE CERTIFICATE', 'OFFICIAL SERVICE CREDENTIAL'),
    'experience': ('EXPERIENCE LETTER', 'CERTIFICATE OF EMPLOYMENT & EXPERIENCE'),
}

SVG_NS = 'http://www.w3.org/2000/svg'
XLINK_NS = 'http://www.w3.org/1999/xlink'
ET.register_namespace('', SVG_NS)
ET.register_namespace('xlink', XLINK_NS)

# Exact path preserving filename casing
CERTIFICATE_SVG_PATH = Path(settings.BASE_DIR) / 'assets' / 'Certificate.svg'

# Red-marked elements removed from the supplied design source
_RED_REMOVED_IDS = {
    'AREAS OF TRAINING & PRACTICAL EXPOSURE',
    'Frame 3',
    'Frame 4',
    (
        'During the internship, she gained practical exposure to office productivity tools, '
        'accounting software, data handling, online form assistance and customer service. '
        'We acknowledge her participation and wish her success in her future endeavours.'
    ),
}

# Hardcoded sample text vector paths replaced by dynamic XML-escaped <text> nodes
_DYNAMIC_REPLACED_IDS = {
    'INTERNSHIP CERTIFICATE',
    'CERTIFICATE OF COMPLETION',
    'Nandini Kumari',
    (
        'has successfully completed her internship at Upay Services from 15 June 2026 to 31 July 2026, '
        'working in the role of Computer Operator Intern under the mentorship of Mr. Suraj Chauhan.'
    ),
}

_CACHED_MTIME = None
_CACHED_BASE_SVG_STR = None


def _safe_xml_text(value, fallback: str = '') -> str:
    raw = str(value if value is not None else '').strip()
    if not raw:
        raw = fallback
    cleaned = ''.join(ch for ch in raw if ch in ('\t', '\n', '\r') or ord(ch) >= 32)
    normalized = ' '.join(cleaned.split())
    return xml_escape(normalized, {"'": '&apos;', '"': '&quot;'})


def _load_prepared_certificate_xml() -> str:
    """Load public_website/assets/Certificate.svg and apply layout adjustments cleanly."""
    global _CACHED_MTIME, _CACHED_BASE_SVG_STR
    stat = CERTIFICATE_SVG_PATH.stat()
    if _CACHED_BASE_SVG_STR is not None and _CACHED_MTIME == stat.st_mtime:
        return _CACHED_BASE_SVG_STR

    raw_svg = CERTIFICATE_SVG_PATH.read_text(encoding='utf-8')
    # If user drops in a pre-tokenized SVG directly, cache and use it as-is
    if '{recipient_name}' in raw_svg and '{qr_code_svg}' in raw_svg:
        _CACHED_BASE_SVG_STR = raw_svg
        _CACHED_MTIME = stat.st_mtime
        return raw_svg

    root = ET.fromstring(raw_svg)
    frame2 = root.find(f'.//{{{SVG_NS}}}g[@id="Frame 2"]')
    if frame2 is None:
        _CACHED_BASE_SVG_STR = raw_svg
        _CACHED_MTIME = stat.st_mtime
        return raw_svg

    # Remove red-marked sections from Frame 2 and Frame 5
    for parent in list(root.iter()):
        for child in list(parent):
            cid = child.attrib.get('id', '')
            if cid in _RED_REMOVED_IDS or cid in _DYNAMIC_REPLACED_IDS:
                parent.remove(child)

    # Move yellow-marked Authorized Signatory block (Frame 5_2) from bottom-center to bottom-left
    signatory_group = frame2.find(f'.//{{{SVG_NS}}}g[@id="Frame 5_2"]')
    if signatory_group is not None:
        signatory_group.attrib['transform'] = 'translate(-913.771, 0)'

    # Replace Frame 7 bottom certificate number / issue date vector paths with placeholder anchor
    frame7 = frame2.find(f'.//{{{SVG_NS}}}g[@id="Frame 7"]')
    if frame7 is not None:
        for child in list(frame7):
            frame7.remove(child)

    # Insert clean dynamic placeholder token comment markers inside Frame 2
    marker = ET.Element(f'{{{SVG_NS}}}g', {'id': 'DynamicCertificateContent'})
    marker.text = '__DYNAMIC_CERTIFICATE_CONTENT__'
    frame2.append(marker)

    qr_group = ET.Element(f'{{{SVG_NS}}}g', {'id': 'VerificationQRBox'})
    qr_group.text = '__DYNAMIC_QR_BOX__'
    frame2.append(qr_group)

    serialized = ET.tostring(root, encoding='unicode')
    _CACHED_BASE_SVG_STR = serialized
    _CACHED_MTIME = stat.st_mtime
    return serialized


def _build_qr_path_data(verify_url: str) -> tuple[str, int]:
    """Generate a compact single-<path> vector QR matrix using Python qrcode."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=0,
    )
    qr.add_data(verify_url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    size = len(matrix)
    cmds = []
    for r_idx, row in enumerate(matrix):
        for c_idx, cell in enumerate(row):
            if cell:
                cmds.append(f'M{c_idx} {r_idx}h1v1h-1z')
    return ''.join(cmds), size


def _format_body_lines(record) -> list[str]:
    org = (record.issuing_organization or 'UPAY SERVICES').strip()
    role = (record.role_or_designation or '').strip()
    dept = (record.department or '').strip()

    if record.start_date and record.completion_date:
        period_str = (
            f"from {record.start_date.strftime('%d %B %Y')} to {record.completion_date.strftime('%d %B %Y')}"
        )
    elif record.completion_date:
        period_str = f"completed on {record.completion_date.strftime('%d %B %Y')}"
    elif record.start_date:
        period_str = f"commencing on {record.start_date.strftime('%d %B %Y')}"
    else:
        period_str = ''

    if record.category == 'intern':
        lead = f'has successfully completed the internship at {org}'
        if period_str:
            lead += f' {period_str}'
        if role:
            lead += f', serving in the role of {role}'
        if dept:
            lead += f' ({dept})'
        lead += '.'
    elif record.category == 'experience':
        lead = f'has worked with {org}'
        if role:
            lead += f' as {role}'
        if dept:
            lead += f' in {dept}'
        if period_str:
            lead += f' {period_str}'
        lead += '.'
    else:
        lead = f'has been associated with {org}'
        if role:
            lead += f' in the capacity of {role}'
        if dept:
            lead += f' ({dept})'
        if period_str:
            lead += f' {period_str}'
        lead += '.'

    lines = textwrap.wrap(lead, width=72)
    remarks = (record.remarks or '').strip()
    if remarks:
        remark_lines = textwrap.wrap(remarks[:240], width=76)
        lines.extend(remark_lines[:3])
    else:
        lines.append('We acknowledge their contribution and wish them continued success in all future endeavours.')
    return lines[:6]


def render_certificate_svg(record, *, base_url: str = '') -> str:
    """Render SVG dynamically in memory from CertificateRecord + Certificate.svg + QR link."""
    resolved_base = (base_url or getattr(settings, 'PUBLIC_WEBSITE_URL', 'https://upayservices.com')).rstrip('/')
    verify_url = f"{resolved_base}/verify-certificate/?number={quote(str(record.certificate_number or '').strip())}"

    default_title, default_subtitle = CATEGORY_TITLES.get(
        record.category,
        ('CERTIFICATE', 'OFFICIAL VERIFICATION RECORD'),
    )
    cert_title = (record.certificate_type or default_title).strip().upper()
    if cert_title == 'INTERNSHIP COMPLETION CERTIFICATE (TEST ONLY)':
        cert_title = 'INTERNSHIP CERTIFICATE (TEST ONLY)'

    recipient = _safe_xml_text(record.recipient_name)
    cert_no = _safe_xml_text(record.certificate_number)
    issue_str = record.issue_date.strftime('%d %B %Y').upper() if record.issue_date else ''
    body_lines = _format_body_lines(record)

    qr_d, matrix_size = _build_qr_path_data(verify_url)
    qr_box_size = 300.0
    scale = qr_box_size / float(matrix_size or 1)
    qr_block = (
        '<rect x="2960" y="155" width="380" height="430" rx="18" fill="#FFFFFF" stroke="#003061" stroke-width="5"/>'
        f'<g transform="translate(3000, 185) scale({scale:.4f})">'
        f'<path d="{qr_d}" fill="#003061"/>'
        '</g>'
        '<text x="3150" y="548" text-anchor="middle" font-family="Inter, Arial, Helvetica, sans-serif" '
        'font-size="34" font-weight="700" letter-spacing="2" fill="#003061">SCAN TO VERIFY</text>'
    )

    body_tspans = ''.join(
        f'<tspan x="1754" dy="{0 if idx == 0 else 66}">{_safe_xml_text(line)}</tspan>'
        for idx, line in enumerate(body_lines)
    )

    watermark = ''
    if getattr(record, 'status', 'valid') != 'valid':
        watermark = (
            '<text x="1754" y="1320" text-anchor="middle" transform="rotate(-20 1754 1320)" '
            'font-family="Inter, Arial, Helvetica, sans-serif" font-size="220" font-weight="800" '
            'fill="#EF4444" fill-opacity="0.14">REVOKED</text>'
        )
    elif 'TEST ONLY' in (record.recipient_name or '').upper() or 'TEST' in (record.certificate_number or '').upper():
        watermark = (
            '<text x="1754" y="1320" text-anchor="middle" transform="rotate(-20 1754 1320)" '
            'font-family="Inter, Arial, Helvetica, sans-serif" font-size="180" font-weight="800" '
            'fill="#0964BF" fill-opacity="0.10">TEST ONLY PREVIEW</text>'
        )

    dynamic_content = (
        f'{watermark}'
        f'<text x="1754" y="790" text-anchor="middle" font-family="Inter, Arial, Helvetica, sans-serif" '
        f'font-size="112" font-weight="800" letter-spacing="4" fill="#012859">{_safe_xml_text(cert_title)}</text>'
        f'<text x="1754" y="925" text-anchor="middle" font-family="Inter, Arial, Helvetica, sans-serif" '
        f'font-size="52" font-weight="700" letter-spacing="4" fill="#F66300">{_safe_xml_text(default_subtitle)}</text>'
        f'<text x="1754" y="1165" text-anchor="middle" font-family="Georgia, \'Times New Roman\', serif" '
        f'font-size="126" font-weight="700" fill="#0964BF">{recipient}</text>'
        f'<line x1="880" y1="1205" x2="2628" y2="1205" stroke="#CBD5E1" stroke-width="3"/>'
        f'<text x="1754" y="1315" text-anchor="middle" font-family="Inter, Arial, Helvetica, sans-serif" '
        f'font-size="44" font-weight="400" fill="#353434">{body_tspans}</text>'
        f'<text x="278" y="2305" text-anchor="start" font-family="Inter, Arial, Helvetica, sans-serif" '
        f'font-size="44" font-weight="700" letter-spacing="1.5" fill="#353434">CERTIFICATE NO. {cert_no}</text>'
        f'<text x="3230" y="2305" text-anchor="end" font-family="Inter, Arial, Helvetica, sans-serif" '
        f'font-size="44" font-weight="700" letter-spacing="1.5" fill="#353434">ISSUED: {_safe_xml_text(issue_str)}</text>'
    )

    template = _load_prepared_certificate_xml()
    if '{recipient_name}' in template and '{qr_code_svg}' in template:
        return template.format(
            certificate_number=cert_no,
            recipient_name=recipient,
            certificate_title=_safe_xml_text(cert_title),
            certificate_subtitle=_safe_xml_text(default_subtitle),
            issue_date_upper=_safe_xml_text(issue_str),
            body_lines=body_tspans,
            qr_code_svg=qr_block,
        )

    return template.replace('__DYNAMIC_CERTIFICATE_CONTENT__', dynamic_content).replace('__DYNAMIC_QR_BOX__', qr_block)
