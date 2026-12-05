from .base import *  # noqa: F401,F403

DEBUG = True

# Cookies must work over plain http://localhost in development.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
