import importlib.util
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path):
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, val = line.split('=', 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-upay-tools-dev-only-replace-in-production-env',
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'yes')

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        'DJANGO_ALLOWED_HOSTS',
        'localhost,127.0.0.1,tools.localhost,tools.upayservices.com,testserver' if DEBUG else 'tools.upayservices.com',
    ).split(',')
    if h.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'portal',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    *(
        ['whitenoise.middleware.WhiteNoiseMiddleware']
        if importlib.util.find_spec('whitenoise') is not None
        else []
    ),
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'portal' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

_use_sqlite_default = 'True' if DEBUG else 'False'
if os.environ.get('TOOLS_USE_SQLITE', _use_sqlite_default).lower() in ('1', 'true', 'yes'):
    if not DEBUG:
        raise ImproperlyConfigured('TOOLS_USE_SQLITE cannot be enabled when DJANGO_DEBUG is False.')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('TOOLS_DB_NAME', 'upay_tools_db'),
            'USER': os.environ.get('TOOLS_DB_USER', 'upay_tools'),
            'PASSWORD': os.environ.get('TOOLS_DB_PASSWORD', ''),
            'HOST': os.environ.get('TOOLS_DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('TOOLS_DB_PORT', '3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }

LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'portal' / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Isolated session/CSRF cookies for tools.upayservices.com
SESSION_COOKIE_NAME = 'upay_tools_sessionid'
CSRF_COOKIE_NAME = 'upay_tools_csrftoken'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = os.environ.get('SESSION_COOKIE_SAMESITE', 'Lax')
CSRF_COOKIE_SAMESITE = os.environ.get('CSRF_COOKIE_SAMESITE', 'Lax')
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = os.environ.get('SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin')
X_FRAME_OPTIONS = 'DENY'

TOOLS_PUBLIC_URL = os.environ.get(
    'TOOLS_PUBLIC_URL',
    'http://127.0.0.1:8001' if DEBUG else 'https://tools.upayservices.com',
).rstrip('/')
TOOLS_STORAGE_ROOT = os.environ.get(
    'TOOLS_STORAGE_ROOT',
    str(BASE_DIR.parent / '.upay_tools_storage'),
)
TOOLS_SESSION_TIMEOUT_SECONDS = int(os.environ.get('TOOLS_SESSION_TIMEOUT_SECONDS', '600'))
TOOLS_INTERNAL_API_SECRET = os.environ.get('TOOLS_INTERNAL_API_SECRET', '')

FIREBASE_SERVICE_ACCOUNT_PATH = os.environ.get('FIREBASE_SERVICE_ACCOUNT_PATH', '').strip()
FIREBASE_WEB_API_KEY = os.environ.get('FIREBASE_WEB_API_KEY', '').strip()

_local_csrf = 'http://127.0.0.1:8001,http://localhost:8001,http://tools.localhost:8001'
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get('CSRF_TRUSTED_ORIGINS', _local_csrf if DEBUG else 'https://tools.upayservices.com').split(',')
    if o.strip()
]

if not DEBUG:
    def _contains_localhost(values):
        return any('localhost' in v.lower() or '127.0.0.1' in v for v in values)

    if SECRET_KEY.startswith('django-insecure-') or len(SECRET_KEY) < 50:
        raise ImproperlyConfigured('Production requires a strong DJANGO_SECRET_KEY (at least 50 characters).')
    if not os.environ.get('DJANGO_ALLOWED_HOSTS', '').strip() or '*' in ALLOWED_HOSTS:
        raise ImproperlyConfigured('Production requires explicit non-wildcard DJANGO_ALLOWED_HOSTS.')
    if not DATABASES['default'].get('NAME') or not DATABASES['default'].get('USER') or not DATABASES['default'].get('HOST'):
        raise ImproperlyConfigured('Production requires TOOLS_DB_NAME, TOOLS_DB_USER, and TOOLS_DB_HOST.')
    if not TOOLS_PUBLIC_URL or _contains_localhost([TOOLS_PUBLIC_URL]):
        raise ImproperlyConfigured('Production requires non-localhost TOOLS_PUBLIC_URL (https://tools.upayservices.com).')
    if not CSRF_TRUSTED_ORIGINS or _contains_localhost(CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured('Production requires non-localhost CSRF_TRUSTED_ORIGINS.')
    if not TOOLS_INTERNAL_API_SECRET or len(TOOLS_INTERNAL_API_SECRET) < 32:
        raise ImproperlyConfigured('Production requires a strong TOOLS_INTERNAL_API_SECRET (>= 32 characters).')

    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = os.environ.get('SECURE_SSL_REDIRECT', 'True').lower() in ('1', 'true', 'yes')
    # Allow internal Docker service-to-service HTTP calls from public_website and container healthchecks
    SECURE_REDIRECT_EXEMPT = [r'^internal/api/', r'^healthz$']
    if os.environ.get('SECURE_USE_PROXY_SSL_HEADER', 'True').lower() in ('1', 'true', 'yes'):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get('SECURE_HSTS_INCLUDE_SUBDOMAINS', 'True').lower() in ('1', 'true', 'yes')
    SECURE_HSTS_PRELOAD = os.environ.get('SECURE_HSTS_PRELOAD', 'False').lower() in ('1', 'true', 'yes')
