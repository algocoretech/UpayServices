"""Strict allowlist HTML sanitizer for saved Experience and Internship Letters."""
import html
import re
from html.parser import HTMLParser


ALLOWED_LETTER_TAGS = {
    'p', 'br', 'strong', 'b', 'em', 'i', 'u',
    'ul', 'ol', 'li', 'blockquote', 'h3', 'h4', 'div', 'span',
}
VOID_TAGS = {'br'}
FORBIDDEN_MARKUP_RE = re.compile(
    r'(<\s*(script|style|iframe|object|embed|svg|link|meta|base|form|input|button|video|audio|canvas|applet)\b|on[a-z]+\s*=|javascript\s*:|vbscript\s*:|data\s*:text/html)',
    re.IGNORECASE,
)


class UnsafeLetterContentError(Exception):
    """Raised when letter content contains disallowed scripts, active content, or unsafe attributes."""


class _AllowlistHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out: list[str] = []
        self.skip_depth = 0
        self.stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        if tag_l not in ALLOWED_LETTER_TAGS:
            return
        safe_attrs = []
        for k, v in attrs:
            kl = (k or '').lower().strip()
            val = (v or '').strip()
            if kl.startswith('on') or 'javascript:' in val.lower() or 'expression(' in val.lower():
                raise UnsafeLetterContentError('Unsafe HTML attribute or script handler detected.')
            if kl == 'style':
                align_match = re.search(r'text-align\s*:\s*(left|right|center|justify)\b', val, re.IGNORECASE)
                if align_match:
                    safe_attrs.append(f'style="text-align: {align_match.group(1).lower()};"')
        attr_str = (' ' + ' '.join(safe_attrs)) if safe_attrs else ''
        if tag_l in VOID_TAGS:
            self.out.append(f'<{tag_l}>')
        else:
            self.out.append(f'<{tag_l}{attr_str}>')
            self.stack.append(tag_l)

    def handle_startendtag(self, tag, attrs):
        tag_l = tag.lower()
        if tag_l in VOID_TAGS:
            self.out.append(f'<{tag_l}>')

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        if tag_l not in ALLOWED_LETTER_TAGS or tag_l in VOID_TAGS:
            return
        if tag_l in self.stack:
            while self.stack:
                top = self.stack.pop()
                self.out.append(f'</{top}>')
                if top == tag_l:
                    break

    def handle_data(self, data):
        self.out.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        self.out.append(f'&{name};')

    def handle_charref(self, name):
        self.out.append(f'&#{name};')

    def get_html(self) -> str:
        while self.stack:
            self.out.append(f'</{self.stack.pop()}>')
        return ''.join(self.out).strip()


def sanitize_letter_html(raw_html: str) -> str:
    """Validate and sanitize rich-text letter HTML to a strict formatting allowlist."""
    text = (raw_html or '').strip()
    if not text:
        raise UnsafeLetterContentError('Letter content cannot be empty.')

    if FORBIDDEN_MARKUP_RE.search(text):
        raise UnsafeLetterContentError(
            'Scripts, active tags, and inline event handlers are not allowed in letter content.'
        )

    parser = _AllowlistHTMLSanitizer()
    parser.feed(text)
    parser.close()
    cleaned = parser.get_html()
    plain = re.sub(r'<[^>]+>', '', html.unescape(cleaned)).strip()
    if not plain:
        raise UnsafeLetterContentError('Letter content cannot be empty.')
    return cleaned
