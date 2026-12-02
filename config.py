import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    # Keep this value stable between app restarts. Set SECRET_KEY in Render's
    # Environment settings for production; the fallback is only for local development.
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-only-change-this-secret-key"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'sari_sari_tech.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Session cookies are browser-session-only, inaccessible to JavaScript, and HTTPS-only on Render.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Use secure cookies on Render (HTTPS), but allow cookies on local http://localhost.
    # SESSION_COOKIE_SECURE can override this setting when needed.
    SESSION_COOKIE_SECURE = os.getenv(
        "SESSION_COOKIE_SECURE",
        "true" if os.getenv("RENDER") else "false"
    ).lower() == "true"
    PERMANENT_SESSION_LIFETIME = 1800
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024

