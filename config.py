import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

class Config:
    # Set a long, fixed SECRET_KEY in your hosting environment. Do not generate it at startup.
    SECRET_KEY = os.getenv("SECRET_KEY", "local-development-only-change-this-secret-key")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'sari_sari_tech.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"connect_args": {"timeout": 15}}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite:") else {}
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Keep false locally; set SESSION_COOKIE_SECURE=true on HTTPS production hosting.
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = 1800
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024


    # SMTP settings for one-time login verification emails. Keep credentials in .env.
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "")
    MAIL_TIMEOUT = int(os.getenv("MAIL_TIMEOUT", "10"))
    LOGIN_CODE_EXPIRY_MINUTES = 10
    LOGIN_CODE_RESEND_SECONDS = 60
