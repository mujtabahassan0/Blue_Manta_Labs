"""
Development settings for Manta Engage project.
"""
import copy

from .base import *

# Debug settings
DEBUG = True

# Database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", default="manta_engage_dev"),
        "USER": env("DB_USER", default="postgres"),
        "PASSWORD": env("DB_PASSWORD", default="postgres"),
        "HOST": env("DB_HOST", default="localhost"),
        "PORT": env("DB_PORT", default="5432"),
    }
}

# Additional apps for development
INSTALLED_APPS += [
    "debug_toolbar",
    "silk",
]

# Additional middleware for development
MIDDLEWARE += [
    "debug_toolbar.middleware.DebugToolbarMiddleware",
    "silk.middleware.SilkyMiddleware",
]

# Debug toolbar configuration
INTERNAL_IPS = [
    "127.0.0.1",
    "localhost",
]

# CORS settings for development
CORS_ALLOW_ALL_ORIGINS = True

# Email backend for development - Use SMTP for testing
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# Use Redis cache in development for OTP functionality
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": env("REDIS_URL", default="redis://localhost:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
    }
}

# Logging for development - Set to higher levels to reduce console output
LOGGING = copy.deepcopy(
    LOGGING
)  # Create a deep copy to avoid modifying the base LOGGING
LOGGING["loggers"]["django"]["level"] = "WARNING"  # type: ignore
LOGGING["loggers"]["manta_engage"]["level"] = "INFO"  # type: ignore
