from .base import *  # noqa: F401,F403

DEBUG = env("DJANGO_DEBUG") == "1"  # only ever enable locally
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_NAME = env("SESSION_COOKIE_NAME", "sandbox_sessionid")
CSRF_COOKIE_NAME = env("CSRF_COOKIE_NAME", "sandbox_csrftoken")
