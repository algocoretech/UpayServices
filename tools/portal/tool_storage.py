import io
import os
import posixpath
import shutil
import stat
import uuid
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner

ALLOWED_TOOL_EXTENSIONS = {
    '.html', '.htm', '.css', '.js', '.mjs', '.json',
    '.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg',
    '.woff', '.woff2', '.ttf', '.otf', '.eot', '.txt',
}

FORBIDDEN_FILENAMES = {'.htaccess', '.htpasswd', '.env', '.gitignore', 'web.config', 'thumbs.db', '.ds_store'}

MAX_HTML_UPLOAD_BYTES = 2 * 1024 * 1024       # 2 MB single HTML
MAX_ZIP_UPLOAD_BYTES = 10 * 1024 * 1024       # 10 MB ZIP archive
MAX_ZIP_UNCOMPRESSED_BYTES = 25 * 1024 * 1024  # 25 MB extracted content
MAX_ZIP_FILE_COUNT = 150


class ToolPackageError(Exception):
    """Raised when an uploaded tool HTML file or ZIP package fails validation."""


def get_tools_storage_root() -> Path:
    configured = getattr(settings, 'TOOLS_STORAGE_ROOT', None)
    root = Path(configured) if configured else (Path(settings.BASE_DIR).parent / '.upay_tools_storage')
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _is_symlink_zipinfo(zinfo: zipfile.ZipInfo) -> bool:
    mode = (zinfo.external_attr >> 16) & 0o170000
    return mode == stat.S_IFLNK


def _sanitize_archive_member(raw_name: str) -> list[str] | None:
    if not raw_name or '\x00' in raw_name or '\\' in raw_name:
        raise ToolPackageError('Archive contains invalid file paths.')
    if raw_name.startswith('/') or (len(raw_name) >= 2 and raw_name[1] == ':'):
        raise ToolPackageError('Absolute paths are not allowed inside tool packages.')

    parts = [p for p in raw_name.split('/') if p and p != '.']
    if not parts:
        return None
    if any(p == '..' for p in parts):
        raise ToolPackageError('Path traversal ("..") is not allowed in tool packages.')

    if parts[0] == '__MACOSX':
        return None

    leaf = parts[-1].lower()
    if leaf in FORBIDDEN_FILENAMES or leaf.startswith('.env'):
        if parts[0].startswith('.') or leaf in {'.htaccess', '.htpasswd', '.env', 'web.config'}:
            raise ToolPackageError(f'Forbidden file "{parts[-1]}" is not allowed in tool packages.')
        return None

    return parts


def validate_and_stage_tool_upload(uploaded_file) -> dict:
    """Validate uploaded .html/.htm or .zip package and extract safely into a staging folder."""
    if not uploaded_file:
        raise ToolPackageError('Please upload an HTML file or ZIP tool package.')

    orig_name = (getattr(uploaded_file, 'name', '') or '').strip()
    ext = os.path.splitext(orig_name)[1].lower()
    if ext not in ('.html', '.htm', '.zip'):
        raise ToolPackageError('Only .html, .htm, or .zip tool packages are supported.')

    root = get_tools_storage_root()
    stage_rel = f'_staging_{uuid.uuid4().hex}'
    stage_dir = (root / stage_rel).resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)

    try:
        if ext in ('.html', '.htm'):
            raw_bytes = uploaded_file.read()
            if not raw_bytes:
                raise ToolPackageError('Uploaded HTML file is empty.')
            if len(raw_bytes) > MAX_HTML_UPLOAD_BYTES:
                raise ToolPackageError('Standalone HTML tool file must be 2 MB or smaller.')
            target = (stage_dir / 'index.html').resolve()
            target.write_bytes(raw_bytes)
            return {
                'stage_dir': stage_dir,
                'package_type': 'html',
                'entrypoint': 'index.html',
                'total_bytes': len(raw_bytes),
                'file_count': 1,
            }

        raw_zip = uploaded_file.read()
        if not raw_zip:
            raise ToolPackageError('Uploaded ZIP package is empty.')
        if len(raw_zip) > MAX_ZIP_UPLOAD_BYTES:
            raise ToolPackageError('ZIP package must be 10 MB or smaller.')

        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_zip), 'r')
        except zipfile.BadZipFile as exc:
            raise ToolPackageError('Invalid or corrupted ZIP archive.') from exc

        with zf:
            members = []
            total_uncompressed = 0
            for zinfo in zf.infolist():
                if zinfo.is_dir():
                    _sanitize_archive_member(zinfo.filename)
                    continue
                if _is_symlink_zipinfo(zinfo):
                    raise ToolPackageError('Symbolic links are not permitted inside ZIP tool packages.')
                parts = _sanitize_archive_member(zinfo.filename)
                if not parts:
                    continue

                file_ext = os.path.splitext(parts[-1])[1].lower()
                if file_ext not in ALLOWED_TOOL_EXTENSIONS:
                    raise ToolPackageError(
                        f'Disallowed file type "{file_ext or parts[-1]}" in ZIP archive. Only static HTML, CSS, JS, JSON, font, and image files are allowed.'
                    )

                total_uncompressed += max(0, int(zinfo.file_size))
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ToolPackageError('Extracted tool package size exceeds 25 MB safety limit.')
                members.append((zinfo, parts))

            if not members:
                raise ToolPackageError('ZIP archive contains no usable files.')
            if len(members) > MAX_ZIP_FILE_COUNT:
                raise ToolPackageError(f'ZIP archive exceeds maximum limit of {MAX_ZIP_FILE_COUNT} files.')

            top_dirs = {parts[0] for _, parts in members if len(parts) > 1}
            has_root_files = any(len(parts) == 1 for _, parts in members)
            strip_top = not has_root_files and len(top_dirs) == 1

            html_candidates = []
            actual_bytes = 0
            for zinfo, parts in members:
                rel_parts = parts[1:] if strip_top else parts
                rel_posix = posixpath.join(*rel_parts)
                dest = (stage_dir / rel_posix).resolve()
                try:
                    dest.relative_to(stage_dir)
                except ValueError as exc:
                    raise ToolPackageError('Unsafe path detected during archive extraction.') from exc

                dest.parent.mkdir(parents=True, exist_ok=True)
                content = zf.read(zinfo)
                actual_bytes += len(content)
                if actual_bytes > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ToolPackageError('Extracted tool package size exceeds 25 MB safety limit.')
                dest.write_bytes(content)

                if rel_posix.lower().endswith(('.html', '.htm')):
                    html_candidates.append(rel_posix)

            if not html_candidates:
                raise ToolPackageError('ZIP package must contain at least one .html entrypoint file.')

            if 'index.html' in html_candidates:
                entrypoint = 'index.html'
            else:
                root_htmls = sorted([h for h in html_candidates if '/' not in h])
                entrypoint = root_htmls[0] if root_htmls else sorted(html_candidates)[0]

            return {
                'stage_dir': stage_dir,
                'package_type': 'zip',
                'entrypoint': entrypoint,
                'total_bytes': actual_bytes,
                'file_count': len(members),
            }
    except Exception:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def stage_local_html_file(source_path: Path) -> dict:
    raw_bytes = source_path.read_bytes()
    root = get_tools_storage_root()
    stage_dir = (root / f'_staging_{uuid.uuid4().hex}').resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)
    try:
        (stage_dir / 'index.html').write_bytes(raw_bytes)
        return {
            'stage_dir': stage_dir,
            'package_type': 'html',
            'entrypoint': 'index.html',
            'total_bytes': len(raw_bytes),
            'file_count': 1,
        }
    except Exception:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def commit_staged_tool(stage_dir: Path, slug: str) -> str:
    root = get_tools_storage_root()
    safe_slug = ''.join(ch for ch in (slug or '').lower() if ch.isalnum() or ch in ('-', '_')) or 'tool'
    final_rel = f'{safe_slug}/{uuid.uuid4().hex}'
    final_dir = (root / final_rel).resolve()
    final_dir.relative_to(root)
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(stage_dir), str(final_dir))
    return final_rel


def cleanup_tool_dir(rel_or_path) -> None:
    if not rel_or_path:
        return
    root = get_tools_storage_root()
    candidate = Path(rel_or_path)
    target = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return
    if target == root:
        return
    shutil.rmtree(target, ignore_errors=True)


def resolve_tool_asset_path(storage_dir: str, asset_rel_path: str) -> Path | None:
    if not storage_dir or not asset_rel_path or '\x00' in asset_rel_path or '\\' in asset_rel_path:
        return None
    root = get_tools_storage_root()
    base_dir = (root / storage_dir).resolve()
    try:
        base_dir.relative_to(root)
    except ValueError:
        return None
    if not base_dir.exists() or not base_dir.is_dir():
        return None

    clean_rel = asset_rel_path.lstrip('/')
    target = (base_dir / clean_rel).resolve()
    try:
        target.relative_to(base_dir)
    except ValueError:
        return None
    if not target.exists() or not target.is_file():
        return None
    return target


def sign_sandbox_token(*, user_uid: str, tool_slug: str) -> str:
    signer = TimestampSigner(salt='upay-tools-sandbox-asset')
    return signer.sign(f'{user_uid}|{tool_slug}')


def verify_sandbox_token(token: str, *, expected_slug: str, max_age_seconds: int = 3600) -> str | None:
    if not token:
        return None
    signer = TimestampSigner(salt='upay-tools-sandbox-asset')
    try:
        raw = signer.unsign(token, max_age=max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None
    if '|' not in raw:
        return None
    uid, slug = raw.rsplit('|', 1)
    if slug != expected_slug or not uid:
        return None
    return uid
