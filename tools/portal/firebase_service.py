from pathlib import Path
from django.conf import settings

try:
    import firebase_admin
    from firebase_admin import auth as fb_auth, credentials
except ImportError:  # pragma: no cover
    firebase_admin = None
    fb_auth = None
    credentials = None


class FirebaseVerificationError(Exception):
    def __init__(self, message, code='invalid_token'):
        super().__init__(message)
        self.code = code


def _get_firebase_app():
    if firebase_admin is None:
        raise FirebaseVerificationError('firebase-admin package is not installed.', code='sdk_missing')

    if firebase_admin._apps:
        return firebase_admin.get_app()

    raw_path = getattr(settings, 'FIREBASE_SERVICE_ACCOUNT_PATH', '') or ''
    if not raw_path:
        raise FirebaseVerificationError(
            'FIREBASE_SERVICE_ACCOUNT_PATH is not configured on the Tools server.',
            code='not_configured',
        )

    sa_path = Path(raw_path)
    if not sa_path.is_absolute():
        sa_path = Path(settings.BASE_DIR) / sa_path

    if not sa_path.exists():
        raise FirebaseVerificationError(
            'Firebase service account file could not be located on the Tools server.',
            code='missing_service_account',
        )

    cred = credentials.Certificate(str(sa_path))
    return firebase_admin.initialize_app(cred)


def verify_firebase_id_token(id_token: str) -> dict:
    if not id_token or not isinstance(id_token, str):
        raise FirebaseVerificationError('Firebase ID token is required.', code='missing_token')

    app = _get_firebase_app()
    try:
        decoded = fb_auth.verify_id_token(id_token, app=app, check_revoked=True)
    except Exception as exc:
        name = exc.__class__.__name__
        if 'Expired' in name:
            raise FirebaseVerificationError('Firebase ID token has expired.', code='token_expired') from exc
        if 'Revoked' in name:
            raise FirebaseVerificationError('Firebase session has been revoked.', code='token_revoked') from exc
        raise FirebaseVerificationError('Invalid Firebase ID token.', code='invalid_token') from exc

    uid = decoded.get('uid') or decoded.get('sub') or ''
    email = (decoded.get('email') or '').strip().lower()
    if not uid or not email:
        raise FirebaseVerificationError('Firebase token missing required identity claims.', code='invalid_claims')

    return {
        'uid': uid,
        'email': email,
        'email_verified': bool(decoded.get('email_verified', False)),
        'name': decoded.get('name') or '',
    }


def create_firebase_user(*, email: str, password: str, display_name: str = '', disabled: bool = False) -> dict:
    clean_email = (email or '').strip().lower()
    if not clean_email:
        raise FirebaseVerificationError('Email address is required.', code='invalid_email')
    if not password or not isinstance(password, str):
        raise FirebaseVerificationError('Initial password is required.', code='invalid_password')

    app = _get_firebase_app()
    try:
        user_record = fb_auth.create_user(
            email=clean_email,
            password=password,
            display_name=(display_name or '').strip() or None,
            email_verified=False,
            disabled=bool(disabled),
            app=app,
        )
    except Exception as exc:
        name = exc.__class__.__name__
        detail = str(exc).lower()
        if 'EmailAlreadyExists' in name or 'email already exists' in detail:
            raise FirebaseVerificationError(
                'A Firebase Authentication account with this email already exists.',
                code='email_already_exists',
            ) from exc
        if 'InvalidPassword' in name or 'password' in detail:
            raise FirebaseVerificationError(
                'Password rejected by Firebase Authentication. Use at least 8 characters with letters and numbers.',
                code='invalid_password',
            ) from exc
        if 'InvalidEmail' in name or 'invalid email' in detail:
            raise FirebaseVerificationError('Please provide a valid email address.', code='invalid_email') from exc
        raise FirebaseVerificationError(
            f'Firebase user creation failed ({name}).',
            code='firebase_create_error',
        ) from exc

    return {
        'uid': user_record.uid,
        'email': (user_record.email or clean_email).strip().lower(),
        'email_verified': bool(user_record.email_verified),
        'disabled': bool(user_record.disabled),
        'display_name': user_record.display_name or '',
    }


def get_firebase_user_by_email(email: str) -> dict:
    clean_email = (email or '').strip().lower()
    if not clean_email:
        raise FirebaseVerificationError('Email address is required.', code='invalid_email')

    app = _get_firebase_app()
    try:
        user_record = fb_auth.get_user_by_email(clean_email, app=app)
    except Exception as exc:
        name = exc.__class__.__name__
        detail = str(exc).lower()
        if 'UserNotFound' in name or 'no user record' in detail:
            raise FirebaseVerificationError(
                'No existing Firebase Authentication account was found for this email address.',
                code='user_not_found',
            ) from exc
        if 'InvalidEmail' in name or 'invalid email' in detail:
            raise FirebaseVerificationError('Please provide a valid email address.', code='invalid_email') from exc
        raise FirebaseVerificationError(
            f'Firebase account lookup failed ({name}).',
            code='firebase_lookup_error',
        ) from exc

    return {
        'uid': user_record.uid,
        'email': (user_record.email or clean_email).strip().lower(),
        'email_verified': bool(user_record.email_verified),
        'disabled': bool(user_record.disabled),
        'display_name': user_record.display_name or '',
    }


def delete_firebase_user(uid: str) -> None:
    clean_uid = (uid or '').strip()
    if not clean_uid:
        return
    app = _get_firebase_app()
    try:
        fb_auth.delete_user(clean_uid, app=app)
    except Exception as exc:
        name = exc.__class__.__name__
        if 'UserNotFound' in name:
            return
        raise FirebaseVerificationError(
            f'Firebase rollback cleanup failed ({name}).',
            code='firebase_delete_error',
        ) from exc


def update_firebase_user_password(uid: str, new_password: str) -> None:
    app = _get_firebase_app()
    fb_auth.update_user(uid, password=new_password, app=app)
    fb_auth.revoke_refresh_tokens(uid, app=app)
