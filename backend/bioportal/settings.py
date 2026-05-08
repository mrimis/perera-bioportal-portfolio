from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("BIOPORTAL_DATA_DIR", "/data"))


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "insecure-local-development-key-change-me"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG=0.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
CORS_ALLOWED_ORIGINS = env_list("DJANGO_CORS_ALLOWED_ORIGINS")
CORS_ALLOW_CREDENTIALS = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django_celery_beat",
    "accounts",
    "audit",
    "tools",
    "jobs",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "audit.middleware.AuditRequestMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "bioportal.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

WSGI_APPLICATION = "bioportal.wsgi.application"
ASGI_APPLICATION = "bioportal.asgi.application"

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "America/Chicago")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = DATA_DIR / "static"
MEDIA_URL = "/media/"
MEDIA_ROOT = DATA_DIR / "media"
FILE_UPLOAD_TEMP_DIR = DATA_DIR / "tmp"
for required_dir in (STATIC_ROOT, MEDIA_ROOT, FILE_UPLOAD_TEMP_DIR):
    required_dir.mkdir(parents=True, exist_ok=True)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

MAX_UPLOAD_SIZE_GB = int(os.getenv("MAX_UPLOAD_SIZE_GB", "10"))
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_GB * 1024 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE_BYTES
FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

SESSION_COOKIE_AGE = int(os.getenv("SESSION_COOKIE_AGE_SECONDS", "1800"))
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", "30"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("REFRESH_TOKEN_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Perera Lab Bioinformatics Platform API",
    "DESCRIPTION": "Backend API for authenticated, queued execution of PLINK, Beagle, and Flare workflows.",
    "VERSION": "0.1.0",
}

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT_SECONDS", "20"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Perera Lab BioPortal <noreply@localhost>")
EMAIL_WEB_INBOX_URL = os.getenv("EMAIL_WEB_INBOX_URL", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_TIME_LIMIT = int(os.getenv("TOOL_JOB_TIMEOUT_SECONDS", "86400")) + 300
CELERY_TASK_SOFT_TIME_LIMIT = int(os.getenv("TOOL_JOB_TIMEOUT_SECONDS", "86400"))
CELERY_BEAT_SCHEDULE = {
    "cleanup-expired-audit-logs": {
        "task": "audit.tasks.cleanup_expired_audit_logs",
        "schedule": 60 * 60,
    },
    "cleanup-expired-job-artifacts": {
        "task": "jobs.tasks.cleanup_expired_job_artifacts",
        "schedule": 60 * 60,
    },
}

TOOL_ROOT = Path(os.getenv("TOOL_ROOT", "/opt/bio-tools"))
PLINK19_BIN = os.getenv("PLINK19_BIN", str(TOOL_ROOT / "plink1.9" / "plink"))
PLINK20_BIN = os.getenv("PLINK20_BIN", str(TOOL_ROOT / "plink2" / "plink2"))
GCTA_BIN = os.getenv("GCTA_BIN", "/usr/local/bin/gcta64")
BEAGLE_JAR = os.getenv("BEAGLE_JAR", str(TOOL_ROOT / "beagle" / "beagle.jar"))
FLARE_JAR = os.getenv("FLARE_JAR", str(TOOL_ROOT / "flare" / "flare.jar"))
METAXCAN_SOFTWARE_DIR = Path(os.getenv("METAXCAN_SOFTWARE_DIR", str(TOOL_ROOT / "metaxcan" / "software")))
FASTQC_BIN = os.getenv("FASTQC_BIN", str(TOOL_ROOT / "fastqc" / "FastQC" / "fastqc"))
FASTP_BIN = os.getenv("FASTP_BIN", str(TOOL_ROOT / "fastp" / "fastp"))
GATK_BIN = os.getenv("GATK_BIN", str(TOOL_ROOT / "gatk" / "gatk-4.6.2.0" / "gatk"))
SALMON_BIN = os.getenv("SALMON_BIN", str(TOOL_ROOT / "salmon" / "salmon-linux-x86_64" / "bin" / "salmon"))
BWA_BIN = os.getenv("BWA_BIN", "bwa")
SAMTOOLS_BIN = os.getenv("SAMTOOLS_BIN", "samtools")
JAVA_BIN = os.getenv("JAVA_BIN", "java")
PYTHON_BIN = os.getenv("PYTHON_BIN", "python")
ALLOW_ADVANCED_TOOL_ARGS = env_bool("ALLOW_ADVANCED_TOOL_ARGS", DEBUG)
TOOL_JOB_TIMEOUT_SECONDS = int(os.getenv("TOOL_JOB_TIMEOUT_SECONDS", "86400"))
USER_LOG_RETENTION_DAYS = int(os.getenv("USER_LOG_RETENTION_DAYS", "7"))
JOB_LOG_RETENTION_DAYS = int(os.getenv("JOB_LOG_RETENTION_DAYS", "7"))

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("DJANGO_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("DJANGO_COOKIE_SECURE", False)
X_FRAME_OPTIONS = "DENY"
