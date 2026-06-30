"""WSGI entry point for production servers.

Examples:
    waitress-serve --listen=0.0.0.0:8000 wsgi:app      (Windows / cross-platform)
    gunicorn --bind 0.0.0.0:8000 wsgi:app              (Linux)
"""
from app import app

if __name__ == "__main__":
    from waitress import serve
    import os

    serve(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
