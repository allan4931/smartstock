"""Settings shared by every environment. All data lives in PostgreSQL (Supabase); there is no other datastore."""
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
sys.path.insert(0, str(BASE_DIR / "apps"))  # lets apps be imported as `organisations`, `sales`, ...


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError("Missing required environment variable: %s" % name)
    return value


def env_list(name):
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


def database_from_url(url):
    u = urlparse(url)
    pooled = env("DB_POOLED") == "1"  # Supabase transaction pooler (port 6543) needs these two options
    options = {"sslmode": env("DB_SSLMODE", "require")}
    if pooled:
        options["prepare_threshold"] = None
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": u.path.lstrip("/") or "postgres",
        "USER": unquote(u.username or ""),
        "PASSWORD": unquote(u.password or ""),
        "HOST": u.hostname or "",
        "PORT": str(u.port or 5432),
        "CONN_MAX_AGE": int(env("CONN_MAX_AGE", "60")),
        "DISABLE_SERVER_SIDE_CURSORS": pooled,
        "OPTIONS": options,
    }


SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
DEBUG = False
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_CREDENTIALS = True

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "corsheaders", "rest_framework",
    "organisations", "inventory", "accounting", "sales", "expenses", "customers", "suppliers",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request",
    "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages"]}}]
DATABASES = {"default": database_from_url(env("DATABASE_URL", required=True))}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_RATES": {"auth": env("AUTH_RATE_LIMIT", "10/min"), "assistant": env("ASSISTANT_RATE_LIMIT", "20/min"), "resend": "5/hour"},
    "NUM_PROXIES": 1,  # nginx sets X-Forwarded-For; without this every visitor would share one rate-limit bucket
}
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.%s" % n} for n in
    ("UserAttributeSimilarityValidator", "MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator")]

# Cookie names differ per environment so production and sandbox never share sessions.
SESSION_COOKIE_NAME = env("SESSION_COOKIE_NAME", "sessionid")
CSRF_COOKIE_NAME = env("CSRF_COOKIE_NAME", "csrftoken")
SESSION_COOKIE_DOMAIN = env("COOKIE_DOMAIN") or None  # e.g. .mysmartstock.online so the web app can read the CSRF cookie
CSRF_COOKIE_DOMAIN = env("COOKIE_DOMAIN") or None
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # nginx terminates TLS

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
STATIC_URL = "static/"
STATIC_ROOT = env("STATIC_ROOT", str(BASE_DIR / "staticfiles"))
FRONTEND_URL = env("FRONTEND_URL", required=True)  # used in emailed links
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "SmartStock <no-reply@mysmartstock.online>")
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")  # production sets SMTP, see .env.example
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "10"))
PASSWORD_RESET_TIMEOUT = 3600  # reset links last one hour
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "")  # optional: without it the Google button shows "not set up"
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", "")  # optional: without it the assistant reports "not set up" and nothing else is affected
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-sonnet-5-5")
ASSISTANT_TIMEOUT = int(env("ASSISTANT_TIMEOUT", "30"))
LOGGING = {"version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")}}
