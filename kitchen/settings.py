import os
from pathlib import Path
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
PRODUCTION = os.environ.get("FOOD_PRODUCTION") == "1"
SECRET_KEY = os.environ["FOOD_SECRET"] if PRODUCTION else os.getenv("FOOD_SECRET", get_random_secret_key())
DEBUG = False
ALLOWED_HOSTS = ["food.web-line.ru"] if PRODUCTION else ["localhost", "127.0.0.1", "[::1]", "testserver"]
ROOT_URLCONF = "kitchen.urls"
WSGI_APPLICATION = "kitchen.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "captcha", "menu",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
WHITENOISE_ROOT = BASE_DIR / "dist" if (BASE_DIR / "dist").exists() else None
WHITENOISE_INDEX_FILE = True
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": os.environ.get("FOOD_DB", BASE_DIR / "food.sqlite3"),
    "OPTIONS": {"timeout": 12, "transaction_mode": "IMMEDIATE"},
}}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in ("UserAttributeSimilarityValidator", "MinimumLengthValidator",
                 "CommonPasswordValidator", "NumericPasswordValidator")
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Moscow"
USE_TZ = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = PRODUCTION
SECURE_HSTS_SECONDS = 86400 if PRODUCTION else 0
if PRODUCTION:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_FAILURE_VIEW = "menu.views.csrf_failure"
CAPTCHA_LENGTH = 5
CAPTCHA_FONT_SIZE = 30
CAPTCHA_LETTER_ROTATION = (-18, 18)
CAPTCHA_2X_IMAGE = False
CAPTCHA_FOREGROUND_COLOR = "#0e493b"
CAPTCHA_BACKGROUND_COLOR = "#fcf7e9"
DATA_UPLOAD_MAX_MEMORY_SIZE = 7 * 1024 * 1024
