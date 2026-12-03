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

