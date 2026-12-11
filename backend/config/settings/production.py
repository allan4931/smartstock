from urllib.parse import urlparse

from .base import *  # noqa: F401,F403

DEBUG = False
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")  # real email in production
frontend_url = urlparse(FRONTEND_URL)
if (
    frontend_url.scheme != "https"
    or not frontend_url.netloc
    or not frontend_url.hostname
    or frontend_url.username
    or frontend_url.password
    or frontend_url.path not in ("", "/")
    or frontend_url.query
    or frontend_url.fragment
):
    raise RuntimeError("FRONTEND_URL must be the public HTTPS frontend origin.")
frontend_origin = "%s://%s" % (frontend_url.scheme, frontend_url.netloc)
if frontend_origin not in CORS_ALLOWED_ORIGINS:
    raise RuntimeError("FRONTEND_URL must be listed in CORS_ALLOWED_ORIGINS.")
if frontend_origin not in CSRF_TRUSTED_ORIGINS:
    raise RuntimeError("FRONTEND_URL must be listed in CSRF_TRUSTED_ORIGINS.")
if not SESSION_COOKIE_DOMAIN:
    raise RuntimeError("COOKIE_DOMAIN must be set for cross-origin frontend sessions.")
cookie_domain = SESSION_COOKIE_DOMAIN.lstrip(".").lower()
if not any(
    host.lower().lstrip(".") == cookie_domain
    or host.lower().lstrip(".").endswith("." + cookie_domain)
    for host in ALLOWED_HOSTS
):
    raise RuntimeError("COOKIE_DOMAIN must be a parent domain of an allowed API host.")
if not (
    frontend_url.hostname.lower() == cookie_domain
    or frontend_url.hostname.lower().endswith("." + cookie_domain)
):
    raise RuntimeError("COOKIE_DOMAIN must be a parent domain of FRONTEND_URL.")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
