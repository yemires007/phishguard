"""Application configuration.

All settings are read from environment variables so the same code runs
unchanged in local development and in production. Copy `.env.example` to
`.env` and adjust values; `python-dotenv` loads it automatically (see app.py).
"""
import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class Config:
    # --- Security ---
    # Set FLASK_SECRET_KEY in the environment for production so sessions
    # survive restarts. A random key is generated as a dev-only fallback.
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)

    DEBUG = _bool(os.environ.get("FLASK_DEBUG"), default=False)

    # --- Database ---
    # DB_BACKEND = "sqlite" (default, zero-setup) or "mysql".
    DB_BACKEND = os.environ.get("DB_BACKEND", "sqlite").strip().lower()
    SQLITE_PATH = os.environ.get(
        "SQLITE_PATH", os.path.join(BASE_DIR, "phishguard.db")
    )
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DB = os.environ.get("MYSQL_DB", "phishguard")

    # --- ML models / uploads ---
    MODEL_DIR = os.environ.get("MODEL_DIR", os.path.join(BASE_DIR, "models"))
    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "static", "uploads")
    )
    MAX_CONTENT_LENGTH = int(
        os.environ.get("MAX_CONTENT_LENGTH", str(8 * 1024 * 1024))  # 8 MB
    )
