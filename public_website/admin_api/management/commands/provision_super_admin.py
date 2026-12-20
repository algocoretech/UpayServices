import os
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction

from admin_api.firebase_service import FirebaseVerificationError, get_firebase_user_by_email
from admin_api.models import AdminAuditLog, AdminUserProfile


class Command(BaseCommand):
    help = (
        'Idempotently provision or link the initial Super Admin using an already '
        'registered and verified Firebase Authentication email.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--email',
            required=True,
            help='Registered and verified Firebase email address for the Super Admin.',
        )
        parser.add_argument(
            '--name',
            default='',
            help='Optional full display name (falls back to Firebase display name or email prefix).',
        )
        parser.add_argument(
            '--mobile',
            default='',
            help='Optional mobile number.',
        )
        parser.add_argument(
            '--allow-additional',
            action='store_true',
            help='Allow provisioning if a different active Super Admin already exists.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        raw_email = (options['email'] or '').strip().lower()
        try:
            validate_email(raw_email)
        except ValidationError as exc:
            raise CommandError('Please provide a valid email address.') from exc

        # Optional environment allowlist guard (if configured in public_website/.env)
        allowlist_raw = os.environ.get('SUPER_ADMIN_ALLOWED_EMAILS', '').strip()
        if allowlist_raw:
            allowed = {e.strip().lower() for e in allowlist_raw.split(',') if e.strip()}
            if raw_email not in allowed:
                raise CommandError(
                    'This email is not permitted by SUPER_ADMIN_ALLOWED_EMAILS.'
                )

        # Prevent silent provisioning of an additional unauthorized Super Admin
        existing_other_sa = (
            AdminUserProfile.objects.filter(role='super_admin', is_active=True)
            .exclude(email__iexact=raw_email)
            .first()
        )
        if existing_other_sa and not options.get('allow_additional'):
            raise CommandError(
                f'An active Super Admin ({existing_other_sa.email}) already exists. '
                'Refusing to provision another Super Admin without --allow-additional.'
            )

        # Resolve and validate account via Firebase Admin SDK (no password stored or touched)
        try:
            fb_user = get_firebase_user_by_email(raw_email)
        except FirebaseVerificationError as exc:
            raise CommandError(str(exc)) from exc

        if fb_user['disabled']:
            raise CommandError('Firebase user account is disabled. Enable it in Firebase first.')

        if not fb_user['email_verified']:
            raise CommandError(
                'Firebase email is NOT verified. Verify the email in Firebase Authentication before provisioning.'
            )

        uid = fb_user['uid']
        resolved_email = fb_user['email']
        requested_name = (options.get('name') or '').strip()
        requested_mobile = (options.get('mobile') or '').strip()

        by_uid = AdminUserProfile.objects.select_for_update().filter(user_uid=uid).first()
        by_email = AdminUserProfile.objects.select_for_update().filter(email__iexact=resolved_email).first()

        if by_uid and by_email and by_uid.pk != by_email.pk:
            raise CommandError(
                'Conflicting AdminUserProfile records exist for this Firebase UID and email. '
                'Resolve manually before re-running.'
            )

        profile = by_uid or by_email
        User = get_user_model()
        dj_user, _ = User.objects.get_or_create(
            username=uid[:150],
            defaults={
                'email': resolved_email,
                'is_active': True,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        dj_user.email = resolved_email
        dj_user.is_active = True
        dj_user.is_staff = True
        dj_user.is_superuser = True
        dj_user.set_unusable_password()
        dj_user.save()

        created = profile is None
        fallback_name = fb_user['display_name'] or resolved_email.split('@', 1)[0].replace('.', ' ').title()
        if created:
            profile = AdminUserProfile.objects.create(
                user=dj_user,
                user_uid=uid,
                full_name=requested_name or fallback_name,
                email=resolved_email,
                mobile_number=requested_mobile,
                role='super_admin',
                is_active=True,
            )
            action_msg = f'Provisioned initial Super Admin ({profile.user_code})'
        else:
            profile.user = dj_user
            profile.user_uid = uid
            profile.email = resolved_email
            profile.role = 'super_admin'
            profile.is_active = True
            if requested_name:
                profile.full_name = requested_name
            elif not profile.full_name:
                profile.full_name = fallback_name
            if requested_mobile:
                profile.mobile_number = requested_mobile
            profile.save()
            action_msg = f'Updated/linked Super Admin ({profile.user_code})'

        AdminAuditLog.objects.create(
            actor_uid=profile.user_uid,
            actor_name=profile.full_name,
            actor_role='super_admin',
            action=action_msg,
            action_type='security',
            target_module='User & Access Roles',
            target_ref=profile.user_code,
            outcome='Success',
        )

        verb = 'Created' if created else 'Updated'
        self.stdout.write(
            self.style.SUCCESS(
                f'{verb} Super Admin profile {profile.user_code} '
                f'for {profile.email} (UID: {profile.user_uid}, role={profile.role}, is_active={profile.is_active}).'
            )
        )
