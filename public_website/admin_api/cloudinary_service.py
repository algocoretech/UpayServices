import io
import os
import re
import uuid
from urllib.parse import urlparse

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from PIL import Image, UnidentifiedImageError


PRODUCTION_ROOT_FOLDER = 'upay-services/production'
CONTRIBUTOR_ROLE_ID = 'cld::role::folder::contributor'

ALLOWED_UPLOAD_EXTS = {'.png', '.jpg', '.jpeg', '.webp'}
EXT_TO_PILLOW_FORMAT = {
    '.png': 'PNG',
    '.jpg': 'JPEG',
    '.jpeg': 'JPEG',
    '.webp': 'WEBP',
}
PILLOW_FORMAT_TO_EXT = {
    'PNG': '.png',
    'JPEG': '.jpg',
    'WEBP': '.webp',
}
ALLOWED_MIME_TYPES = {
    'image/png',
    'image/jpeg',
    'image/jpg',
    'image/pjpeg',
    'image/webp',
    'application/octet-stream',
}

MAX_UPLOAD_BYTES = 1 * 1024 * 1024  # 1 MB for all images
MAX_DOCUMENT_PDF_BYTES = 5 * 1024 * 1024  # 5 MB for personal document PDFs
ALLOWED_DOCUMENT_PDF_MIMES = {'application/pdf', 'application/x-pdf', 'application/octet-stream'}
MIN_IMAGE_DIMENSION = 1
MAX_IMAGE_DIMENSION = 8000
MAX_IMAGE_PIXELS = 32_000_000

PUBLIC_MODULE_FOLDER_MAP = {
    'hero': 'hero',
    'services': 'services',
    'branches': 'branches',
    'team': 'team',
    'gallery': 'gallery',
    'offers': 'offers',
    'testimonials': 'testimonials',
    'registrations': 'registrations',
}

ADMIN_ONLY_MODULE_FOLDER_MAP = {
    'employees': 'employees',
    'interns': 'interns',
    'admin_users': 'admin_users',
    'profile': 'profiles',
}


class CloudinaryConfigError(Exception):
    """Raised when Cloudinary credentials are missing or malformed."""


class CloudinaryUploadError(Exception):
    """Raised when uploading or signing a Cloudinary asset fails."""


class ImageValidationError(Exception):
    """Raised when an uploaded image fails format, integrity, size, or dimension checks."""


def parse_cloudinary_url(raw_url: str) -> dict:
    """Parse a cloudinary://api_key:api_secret@cloud_name URL without exposing credentials."""
    value = (raw_url or '').strip()
    if not value:
        raise CloudinaryConfigError('Cloudinary configuration URL is missing.')

    parsed = urlparse(value)
    if parsed.scheme != 'cloudinary' or not parsed.hostname or not parsed.username or not parsed.password:
        raise CloudinaryConfigError('Cloudinary configuration URL format is invalid.')

    return {
        'cloud_name': parsed.hostname,
        'api_key': parsed.username,
        'api_secret': parsed.password,
    }


def get_runtime_cloudinary_credentials() -> dict:
    """Return runtime Cloudinary credentials configured from CLOUDINARY_URL."""
    if hasattr(settings, 'CLOUDINARY_URL'):
        raw_url = settings.CLOUDINARY_URL or ''
    else:
        raw_url = os.environ.get('CLOUDINARY_URL', '')
    return parse_cloudinary_url(raw_url)


def validate_image_upload(upload) -> dict:
    """Strictly validate uploaded file size, extension, MIME header, Pillow format, and dimensions."""
    if upload is None:
        raise ImageValidationError('No image file provided.')

    if getattr(upload, 'size', 0) <= 0:
        raise ImageValidationError('Uploaded file is empty.')

    if upload.size > MAX_UPLOAD_BYTES:
        raise ImageValidationError('Image file exceeds 1 MB maximum upload size.')

    original_name = getattr(upload, 'name', '') or ''
    ext = os.path.splitext(original_name)[1].lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise ImageValidationError('Only PNG, JPG, JPEG, and WebP images are allowed.')

    content_type = (getattr(upload, 'content_type', '') or '').split(';')[0].strip().lower()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise ImageValidationError('Only PNG, JPG, JPEG, and WebP images are allowed.')

    raw_bytes = upload.read()
    try:
        upload.seek(0)
    except Exception:
        pass

    if not raw_bytes:
        raise ImageValidationError('Uploaded file is empty.')

    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ImageValidationError('Image file exceeds 1 MB maximum upload size.')

    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()

        with Image.open(io.BytesIO(raw_bytes)) as img:
            detected_format = (img.format or '').upper()
            expected_format = EXT_TO_PILLOW_FORMAT.get(ext)
            if detected_format not in PILLOW_FORMAT_TO_EXT or detected_format != expected_format:
                raise ImageValidationError(
                    'Invalid image content or mismatched file extension. Allowed formats: PNG, JPG, JPEG, WebP only.'
                )

            width, height = img.size
            if (
                width < MIN_IMAGE_DIMENSION
                or height < MIN_IMAGE_DIMENSION
                or width > MAX_IMAGE_DIMENSION
                or height > MAX_IMAGE_DIMENSION
                or (width * height) > MAX_IMAGE_PIXELS
            ):
                raise ImageValidationError(
                    f'Image dimensions must be between {MIN_IMAGE_DIMENSION}x{MIN_IMAGE_DIMENSION} '
                    f'and {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} pixels.'
                )

            img.load()
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ImageValidationError('Uploaded file is not a valid PNG, JPG, JPEG, or WebP image.') from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels

    return {
        'bytes': raw_bytes,
        'format': detected_format,
        'ext': PILLOW_FORMAT_TO_EXT[detected_format],
        'width': width,
        'height': height,
    }


def resolve_cloudinary_target(folder_key: str, admin_profile) -> dict:
    """Resolve authoritative server-side Cloudinary folder path and delivery type."""
    normalized = (folder_key or '').strip().lower()
    if normalized in PUBLIC_MODULE_FOLDER_MAP:
        subpath = PUBLIC_MODULE_FOLDER_MAP[normalized]
        return {
            'folder_path': f'{PRODUCTION_ROOT_FOLDER}/{subpath}',
            'delivery_type': 'upload',
            'is_private': False,
        }

    if normalized in ADMIN_ONLY_MODULE_FOLDER_MAP:
        if normalized == 'profile':
            raw_code = (getattr(admin_profile, 'user_code', '') or f'usr-{admin_profile.id}').lower()
            safe_code = re.sub(r'[^a-z0-9_-]', '', raw_code) or f'usr-{admin_profile.id}'
            subpath = f'profiles/{safe_code}'
        else:
            subpath = ADMIN_ONLY_MODULE_FOLDER_MAP[normalized]
        return {
            'folder_path': f'{PRODUCTION_ROOT_FOLDER}/{subpath}',
            'delivery_type': 'authenticated',
            'is_private': True,
        }

    raise CloudinaryUploadError('Invalid upload folder mapping.')


def sign_authenticated_cloudinary_url(
    public_id: str,
    *,
    resource_type: str = 'image',
    version=None,
    format_ext: str = '',
) -> str:
    """Generate a signed HTTPS delivery URL for an authenticated Cloudinary asset."""
    creds = get_runtime_cloudinary_credentials()
    clean_ext = format_ext.lstrip('.').lower()
    options = {
        'cloud_name': creds['cloud_name'],
        'api_key': creds['api_key'],
        'api_secret': creds['api_secret'],
        'resource_type': resource_type,
        'type': 'authenticated',
        'sign_url': True,
        'secure': True,
    }
    if version is not None:
        options['version'] = version
    if clean_ext and resource_type == 'image':
        options['format'] = clean_ext

    signed_url, _ = cloudinary.utils.cloudinary_url(public_id, **options)
    return signed_url


def validate_candidate_document_upload(upload) -> dict:
    """
    Validate personal documents for Interns/Employees.
    - Images route through shared 1 MB Pillow validation (PNG/JPG/JPEG/WebP only).
    - PDFs use a separate 5 MB document size limit and inspect actual %PDF- content.
    """
    if upload is None:
        raise ImageValidationError('No document file provided.')

    if getattr(upload, 'size', 0) <= 0:
        raise ImageValidationError('Uploaded document file is empty.')

    original_name = getattr(upload, 'name', '') or ''
    ext = os.path.splitext(original_name)[1].lower()
    if ext == '.pdf':
        if upload.size > MAX_DOCUMENT_PDF_BYTES:
            raise ImageValidationError('PDF document exceeds 5 MB maximum upload size.')
        content_type = (getattr(upload, 'content_type', '') or '').split(';')[0].strip().lower()
        if content_type and content_type not in ALLOWED_DOCUMENT_PDF_MIMES:
            raise ImageValidationError('Uploaded PDF document has an invalid content type.')

        raw_bytes = upload.read()
        try:
            upload.seek(0)
        except Exception:
            pass
        if not raw_bytes or len(raw_bytes) > MAX_DOCUMENT_PDF_BYTES:
            raise ImageValidationError('PDF document exceeds 5 MB maximum upload size.')

        head = raw_bytes[:1024].lstrip()
        if not head.startswith(b'%PDF-'):
            raise ImageValidationError('Uploaded file is not a valid PDF document.')

        return {
            'bytes': raw_bytes,
            'format': 'pdf',
            'ext': '.pdf',
            'resource_type': 'raw',
            'file_size': len(raw_bytes),
        }

    # All non-PDF candidate documents must be valid 1 MB images
    validated = validate_image_upload(upload)
    return {
        'bytes': validated['bytes'],
        'format': validated['ext'].lstrip('.'),
        'ext': validated['ext'],
        'resource_type': 'image',
        'file_size': len(validated['bytes']),
    }


def upload_candidate_document_to_cloudinary(*, file_bytes: bytes, owner_type: str, owner_code: str, ext: str, resource_type: str) -> dict:
    """Upload a private Intern/Employee document under upay-services/production/documents/ using authenticated delivery."""
    if owner_type not in ('intern', 'employee'):
        raise CloudinaryUploadError('Invalid candidate document owner type.')

    creds = get_runtime_cloudinary_credentials()
    safe_code = re.sub(r'[^a-z0-9_-]', '', (owner_code or 'record').lower()) or 'record'
    folder_path = f'{PRODUCTION_ROOT_FOLDER}/documents/{owner_type}s/{safe_code}'
    asset_name = f'{uuid.uuid4().hex[:24]}{ext if resource_type == "raw" else ""}'
    public_id = f'{folder_path}/{asset_name}'

    upload_kwargs = {
        'cloud_name': creds['cloud_name'],
        'api_key': creds['api_key'],
        'api_secret': creds['api_secret'],
        'resource_type': resource_type,
        'type': 'authenticated',
        'public_id': public_id,
        'asset_folder': folder_path,
        'overwrite': False,
        'unique_filename': False,
    }
    if resource_type == 'image':
        upload_kwargs['allowed_formats'] = ['png', 'jpg', 'jpeg', 'webp']

    try:
        result = cloudinary.uploader.upload(io.BytesIO(file_bytes), **upload_kwargs)
    except Exception as exc:
        raise CloudinaryUploadError('Cloud document upload failed.') from exc

    returned_public_id = result.get('public_id') or public_id
    return {
        'public_id': returned_public_id,
        'resource_type': resource_type,
        'delivery_type': 'authenticated',
        'asset_folder': folder_path,
        'format': result.get('format') or ext.lstrip('.'),
        'bytes': result.get('bytes') or len(file_bytes),
    }


def sign_candidate_document_download_url(doc) -> str:
    """Generate a short-lived/signed Cloudinary download URL strictly inside admin endpoints."""
    return sign_authenticated_cloudinary_url(
        doc.cloudinary_public_id,
        resource_type=doc.resource_type or 'image',
        format_ext=doc.file_format or '',
    )


def resign_cloudinary_url_if_authenticated(url: str) -> str:
    """Ensure any stored Cloudinary /image/authenticated/ URL is properly signed for admin display."""
    value = (url or '').strip()
    if not value or '/image/authenticated/' not in value or '/s--' in value:
        return value

    marker = '/image/authenticated/'
    tail = value.split(marker, 1)[1]
    parts = [p for p in tail.split('/') if p]
    if parts and re.fullmatch(r'v\d+', parts[0]):
        version = parts[0][1:]
        public_path = '/'.join(parts[1:])
    else:
        version = None
        public_path = '/'.join(parts)

    public_id, ext = os.path.splitext(public_path)
    if not public_id:
        return value
    try:
        return sign_authenticated_cloudinary_url(public_id, version=version, format_ext=ext)
    except CloudinaryConfigError:
        return value


def upload_image_to_cloudinary(*, file_bytes: bytes, folder_key: str, admin_profile, ext: str) -> dict:
    """Upload validated image bytes to Cloudinary using signed server-side credentials."""
    creds = get_runtime_cloudinary_credentials()
    target = resolve_cloudinary_target(folder_key, admin_profile)
    folder_path = target['folder_path']
    asset_name = uuid.uuid4().hex[:24]
    public_id = f'{folder_path}/{asset_name}'
    delivery_type = target['delivery_type']

    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(file_bytes),
            cloud_name=creds['cloud_name'],
            api_key=creds['api_key'],
            api_secret=creds['api_secret'],
            resource_type='image',
            type=delivery_type,
            public_id=public_id,
            asset_folder=folder_path,
            overwrite=False,
            unique_filename=False,
            allowed_formats=['png', 'jpg', 'jpeg', 'webp'],
        )
    except Exception as exc:
        raise CloudinaryUploadError('Cloud image upload failed.') from exc

    returned_public_id = result.get('public_id') or public_id
    secure_url = result.get('secure_url') or ''

    if target['is_private']:
        secure_url = sign_authenticated_cloudinary_url(
            returned_public_id,
            version=result.get('version'),
            format_ext=result.get('format') or ext,
        )

    if not secure_url:
        raise CloudinaryUploadError('Cloud image upload did not return a secure URL.')

    return {
        'url': secure_url,
        'public_id': returned_public_id,
        'asset_folder': folder_path,
        'delivery_type': delivery_type,
        'format': result.get('format') or ext.lstrip('.'),
        'width': result.get('width'),
        'height': result.get('height'),
        'bytes': result.get('bytes'),
    }
