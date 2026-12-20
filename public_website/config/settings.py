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
    'django-insecure-upay-dev-only-replace-in-production-env',
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'yes')

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver').split(',')
    if h.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'corsheaders',
    'rest_framework',
    'website',
    'tracking',
    'admin_api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    *(
        ['whitenoise.middleware.WhiteNoiseMiddleware']
        if importlib.util.find_spec('whitenoise') is not None
        else []
    ),
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'website.middleware.CustomHTTPErrorMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'website' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'website.context_processors.site_shell_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

if os.environ.get('USE_SQLITE', '').lower() in ('1', 'true', 'yes'):
    if not DEBUG:
        raise ImproperlyConfigured(
            'USE_SQLITE cannot be enabled when DJANGO_DEBUG is False. Configure MySQL via DB_HOST, DB_PORT, DB_NAME, DB_USER, and DB_PASSWORD.'
        )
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
            'NAME': os.environ.get('DB_NAME', 'upay_public_db'),
            'USER': os.environ.get('DB_USER', 'upay_web'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('DB_PORT', '3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }

# Optional external read-only Application Tracking MySQL database ('tracking' alias)
if os.environ.get('TRACKING_DB_HOST') and os.environ.get('TRACKING_DB_NAME'):
    _tracking_engine = os.environ.get('TRACKING_DB_ENGINE', 'mysql').lower()
    if _tracking_engine == 'mysql':
        DATABASES['tracking'] = {
            'ENGINE': 'tracking.readonly_mysql',
            'NAME': os.environ.get('TRACKING_DB_NAME', ''),
            'USER': os.environ.get('TRACKING_DB_USER', ''),
            'PASSWORD': os.environ.get('TRACKING_DB_PASSWORD', ''),
            'HOST': os.environ.get('TRACKING_DB_HOST', ''),
            'PORT': os.environ.get('TRACKING_DB_PORT', '3306'),
            'CONN_MAX_AGE': 60,
            'OPTIONS': {
                'charset': 'utf8mb4',
                'connect_timeout': int(os.environ.get('TRACKING_DB_CONNECT_TIMEOUT', '6')),
            },
            'TEST': {
                'MIRROR': 'default',
            },
        }

DATABASE_ROUTERS = ['tracking.db_router.ExternalTrackingRouter']

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.environ.get('DRF_ANON_RATE', '120/minute'),
        'inquiry': os.environ.get('DRF_INQUIRY_RATE', '10/hour'),
        'tracking': os.environ.get('DRF_TRACKING_RATE', '30/minute'),
        'admin_login': os.environ.get('DRF_ADMIN_LOGIN_RATE', '10/minute'),
        'admin_resend': os.environ.get('DRF_ADMIN_RESEND_RATE', '5/minute'),
        'admin_password_reset_ack': os.environ.get('DRF_ADMIN_PASSWORD_RESET_ACK_RATE', '10/minute'),
        'admin_api': os.environ.get('DRF_ADMIN_API_RATE', '240/minute'),
    },
    'EXCEPTION_HANDLER': 'website.exceptions.custom_drf_exception_handler',
}

# Security & Session hardening
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = os.environ.get('SESSION_COOKIE_SAMESITE', 'Lax')
SESSION_COOKIE_AGE = int(os.environ.get('ADMIN_SESSION_AGE_SECONDS', '28800'))
CSRF_COOKIE_SAMESITE = os.environ.get('CSRF_COOKIE_SAMESITE', 'Lax')
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = os.environ.get('SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin')
X_FRAME_OPTIONS = 'DENY'
if not DEBUG:
    if SECRET_KEY.startswith('django-insecure-') or len(SECRET_KEY) < 50:
        raise ImproperlyConfigured('Production requires a strong DJANGO_SECRET_KEY (at least 50 characters).')
    if not os.environ.get('DJANGO_ALLOWED_HOSTS', '').strip() or '*' in ALLOWED_HOSTS:
        raise ImproperlyConfigured('Production requires explicit non-wildcard DJANGO_ALLOWED_HOSTS.')
    if not DATABASES['default'].get('NAME') or not DATABASES['default'].get('USER') or not DATABASES['default'].get('HOST'):
        raise ImproperlyConfigured('Production requires DB_NAME, DB_USER, and DB_HOST to be set.')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = os.environ.get('SECURE_SSL_REDIRECT', 'True').lower() in ('1', 'true', 'yes')
    SECURE_REDIRECT_EXEMPT = [r'^healthz$']
    if os.environ.get('SECURE_USE_PROXY_SSL_HEADER', 'True').lower() in ('1', 'true', 'yes'):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get('SECURE_HSTS_INCLUDE_SUBDOMAINS', 'True').lower() in ('1', 'true', 'yes')
    SECURE_HSTS_PRELOAD = os.environ.get('SECURE_HSTS_PRELOAD', 'False').lower() in ('1', 'true', 'yes')

# CORS, CSRF, and public/admin URL configuration
_LOCAL_CORS_DEFAULT = 'http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8080,http://localhost:8080'
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('CORS_ALLOWED_ORIGINS', _LOCAL_CORS_DEFAULT if DEBUG else '').split(',')
    if origin.strip()
]
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', _LOCAL_CORS_DEFAULT if DEBUG else '').split(',')
    if origin.strip()
]

# Admin Panel, Public Website, Firebase Admin SDK, Resend & Device Trust Configuration
PUBLIC_WEBSITE_URL = os.environ.get(
    'PUBLIC_WEBSITE_URL',
    'http://127.0.0.1:8000' if DEBUG else 'https://upayservices.com',
).rstrip('/')
ADMIN_PANEL_BASE_URL = os.environ.get(
    'ADMIN_PANEL_BASE_URL',
    'http://127.0.0.1:5500' if DEBUG else '',
).rstrip('/')

if not DEBUG:
    def _contains_localhost(values):
        return any('localhost' in v.lower() or '127.0.0.1' in v for v in values)

    if not ADMIN_PANEL_BASE_URL or _contains_localhost([ADMIN_PANEL_BASE_URL]):
        raise ImproperlyConfigured('Production requires a non-localhost ADMIN_PANEL_BASE_URL (e.g. https://console.upayservices.com).')
    if not CORS_ALLOWED_ORIGINS or _contains_localhost(CORS_ALLOWED_ORIGINS):
        raise ImproperlyConfigured('Production requires explicit non-localhost CORS_ALLOWED_ORIGINS.')
    if not CSRF_TRUSTED_ORIGINS or _contains_localhost(CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured('Production requires explicit non-localhost CSRF_TRUSTED_ORIGINS.')
    if not PUBLIC_WEBSITE_URL or _contains_localhost([PUBLIC_WEBSITE_URL]):
        raise ImproperlyConfigured('Production requires a non-localhost PUBLIC_WEBSITE_URL (e.g. https://upayservices.com).')

# Server-to-server bridge to standalone UPAY Tools Django service (never exposed to browser JS)
TOOLS_SERVICE_URL = os.environ.get(
    'TOOLS_SERVICE_URL',
    'http://127.0.0.1:8001' if DEBUG else '',
).rstrip('/')
TOOLS_INTERNAL_API_SECRET = os.environ.get('TOOLS_INTERNAL_API_SECRET', '')
FIREBASE_SERVICE_ACCOUNT_PATH = os.environ.get('FIREBASE_SERVICE_ACCOUNT_PATH', '')
RESEND_API_KEY = os.environ.get('RESEND_API_KEY', '')
RESEND_FROM_EMAIL = os.environ.get('RESEND_FROM_EMAIL', 'UPAY SERVICES <noreply@upayservices.com>')
CLOUDINARY_URL = os.environ.get('CLOUDINARY_URL', '')
DEVICE_VERIFICATION_EXPIRY_MINUTES = int(os.environ.get('DEVICE_VERIFICATION_EXPIRY_MINUTES', '10'))
DEVICE_TRUST_DAYS = int(os.environ.get('DEVICE_TRUST_DAYS', '7'))
TRUSTED_DEVICE_COOKIE_NAME = 'upay_trusted_device'
PENDING_CHALLENGE_COOKIE_NAME = 'upay_pending_challenge'

# Email & inquiry notification configuration (set via environment in production)
EMAIL_BACKEND = os.environ.get(
    'DJANGO_EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend',
)
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'care@upayservices.com')
INQUIRY_NOTIFICATION_EMAILS = [
    e.strip()
    for e in os.environ.get('INQUIRY_NOTIFICATION_EMAILS', '').split(',')
    if e.strip()
]

# Tracking lockout policy & External Tracking REST API configuration
TRACKING_MAX_ATTEMPTS = 5
TRACKING_FIRST_LOCKOUT_MINUTES = 30
TRACKING_EXTENDED_LOCKOUT_HOURS = 24
TRACKING_API_BASE_URL = os.environ.get('TRACKING_API_BASE_URL', '')
TRACKING_API_VERIFY_PATH = os.environ.get('TRACKING_API_VERIFY_PATH', '/api/v1/applications/verify/')
TRACKING_API_KEY = os.environ.get('TRACKING_API_KEY', '')
TRACKING_API_AUTH_SCHEME = os.environ.get('TRACKING_API_AUTH_SCHEME', 'Bearer')
TRACKING_API_TIMEOUT_SECONDS = int(os.environ.get('TRACKING_API_TIMEOUT_SECONDS', '8'))
