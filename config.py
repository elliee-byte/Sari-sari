import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret-key")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'sari_sari_tech.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Session cookies are browser-session-only, inaccessible to JavaScript, and HTTPS-only on Render.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = bool(os.getenv("RENDER"))
    PERMANENT_SESSION_LIFETIME = 1800
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024

    # Email verification: keep API credentials in the hosting provider's environment settings.
    EMAIL_VERIFICATION_SALT = os.getenv("EMAIL_VERIFICATION_SALT", "sari-sari-email-verification")
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
