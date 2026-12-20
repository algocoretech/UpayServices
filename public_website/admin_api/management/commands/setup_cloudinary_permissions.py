import os

import cloudinary.api
from cloudinary.api_client.call_api import call_json_api
from cloudinary.exceptions import Error as CloudinaryError
from cloudinary.exceptions import NotFound
from django.core.management.base import BaseCommand, CommandError

from admin_api.cloudinary_service import (
    CONTRIBUTOR_ROLE_ID,
    PRODUCTION_ROOT_FOLDER,
    CloudinaryConfigError,
    parse_cloudinary_url,
)


def _find_folder_external_id(folder_path: str, auth_kwargs: dict) -> str:
    """Resolve folder external_id cleanly whether parent/folder already existed or was just created."""
    parent_path, _, folder_name = folder_path.rpartition('/')
    try:
        if parent_path:
            resp = cloudinary.api.subfolders(parent_path, max_results=200, **auth_kwargs)
        else:
            resp = cloudinary.api.root_folders(max_results=200, **auth_kwargs)
    except NotFound:
        return ''

    for item in resp.get('folders', []):
        if item.get('path') == folder_path or item.get('name') == folder_name:
            return item.get('external_id', '')
    return ''


def _ensure_folder_with_external_id(folder_path: str, auth_kwargs: dict) -> tuple[str, bool]:
    """Create folder only if needed and return (external_id, created)."""
    existing_id = _find_folder_external_id(folder_path, auth_kwargs)
    if existing_id:
        return existing_id, False

    created_resp = cloudinary.api.create_folder(folder_path, **auth_kwargs)
    external_id = created_resp.get('external_id', '')
    if not external_id:
        external_id = _find_folder_external_id(folder_path, auth_kwargs)
    if not external_id:
        raise CommandError(f'Folder "{folder_path}" was created but its external_id could not be resolved.')
    return external_id, True


def _principal_has_role(assignments_resp: dict, api_key: str, role_id: str) -> bool:
    """Check whether apiKey principal already holds role_id on the folder."""
    principals = assignments_resp.get('shared_with')
    if principals is None:
        principals = assignments_resp.get('principals')
    if principals is None:
        principals = assignments_resp.get('items') or []
    for entry in principals:
        principal = entry.get('principal') or entry
        p_id = principal.get('id') or entry.get('principal_id') or ''
        p_type = principal.get('type') or entry.get('principal_type') or ''
        if str(p_id) == str(api_key) and (not p_type or p_type == 'apiKey'):
            roles = entry.get('roles') or []
            for r in roles:
                rid = r.get('id') if isinstance(r, dict) else r
                if rid == role_id:
                    return True
    return False


class Command(BaseCommand):
    requires_system_checks = []
    help = (
        'One-time idempotent Cloudinary permission setup: ensures the production folder '
        'exists and assigns cld::role::folder::contributor on it to the CLOUDINARY_URL API key '
        'using credentials from CLOUDINARY_SETUP_URL.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--folder',
            default=PRODUCTION_ROOT_FOLDER,
            help=f'Target Cloudinary folder path (default: {PRODUCTION_ROOT_FOLDER}).',
        )

    def handle(self, *args, **options):
        folder_path = (options['folder'] or PRODUCTION_ROOT_FOLDER).strip().strip('/')
        if not folder_path:
            raise CommandError('Folder path cannot be empty.')

        setup_raw = os.environ.get('CLOUDINARY_SETUP_URL', '')
        runtime_raw = os.environ.get('CLOUDINARY_URL', '')

        try:
            setup_creds = parse_cloudinary_url(setup_raw)
        except CloudinaryConfigError as exc:
            raise CommandError(f'CLOUDINARY_SETUP_URL is missing or invalid: {exc}') from exc

        try:
            runtime_creds = parse_cloudinary_url(runtime_raw)
        except CloudinaryConfigError as exc:
            raise CommandError(f'CLOUDINARY_URL is missing or invalid: {exc}') from exc

        if setup_creds['cloud_name'] != runtime_creds['cloud_name']:
            raise CommandError('CLOUDINARY_SETUP_URL and CLOUDINARY_URL must target the same Cloudinary cloud.')

        setup_auth = {
            'cloud_name': setup_creds['cloud_name'],
            'api_key': setup_creds['api_key'],
            'api_secret': setup_creds['api_secret'],
        }
        target_api_key = runtime_creds['api_key']
        masked_key = f'...{target_api_key[-4:]}' if len(target_api_key) >= 4 else 'configured-key'

        try:
            external_id, created = _ensure_folder_with_external_id(folder_path, setup_auth)
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created Cloudinary folder "{folder_path}" (id={external_id}).'))
            else:
                self.stdout.write(f'Cloudinary folder "{folder_path}" already exists (id={external_id}).')

            current = call_json_api(
                'get',
                ['folder_operations', 'invite', external_id],
                {},
                **setup_auth,
            )

            if _principal_has_role(current, target_api_key, CONTRIBUTOR_ROLE_ID):
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Role {CONTRIBUTOR_ROLE_ID} already assigned on "{folder_path}" for API key ({masked_key}).'
                    )
                )
                return

            call_json_api(
                'post',
                ['folder_operations', 'invite', external_id],
                {
                    'principal': {
                        'id': target_api_key,
                        'type': 'apiKey',
                    },
                    'operation': 'add',
                    'roles': [CONTRIBUTOR_ROLE_ID],
                },
                **setup_auth,
            )

            verified = call_json_api(
                'get',
                ['folder_operations', 'invite', external_id],
                {},
                **setup_auth,
            )
            if not _principal_has_role(verified, target_api_key, CONTRIBUTOR_ROLE_ID):
                raise CommandError(
                    f'Permission update completed but verification did not find {CONTRIBUTOR_ROLE_ID} on "{folder_path}".'
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f'Assigned and verified {CONTRIBUTOR_ROLE_ID} on "{folder_path}" for API key ({masked_key}).'
                )
            )
        except CommandError:
            raise
        except CloudinaryError as exc:
            raise CommandError(f'Cloudinary API setup failed: {exc}') from exc
        except Exception as exc:
            raise CommandError(f'Unexpected Cloudinary setup error: {exc}') from exc
