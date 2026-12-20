import re


PLACEHOLDER_PATTERN = re.compile(r'\[[^\]\n]{2,120}\]')
DRAFT_MARKERS = (
    'draft for business and legal review',
    'draft for review',
    'publication note:',
    'proposed effective date',
)


def find_unresolved_legal_placeholders(body_html: str) -> list[str]:
    """Return a list of unresolved placeholder tokens or draft review markers in legal HTML."""
    text = (body_html or '').strip()
    if not text:
        return ['Policy content is empty.']

    issues: list[str] = []
    seen = set()

    for match in PLACEHOLDER_PATTERN.findall(text):
        cleaned = match.strip()
        if cleaned not in seen:
            seen.add(cleaned)
            issues.append(cleaned)

    lowered = text.lower()
    for marker in DRAFT_MARKERS:
        if marker in lowered and marker not in seen:
            seen.add(marker)
            issues.append(f'Draft marker present: "{marker}"')

    return issues
