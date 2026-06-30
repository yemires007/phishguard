"""Initialize the database schema.

Usage:
    python database.py

Creates the `users` and `scans` tables for whichever backend is configured
(SQLite by default, or MySQL if DB_BACKEND=mysql). Importing app already runs
init_db on startup, so this script is mainly for explicit/manual setup.
"""
from app import app
from db import init_db

if __name__ == "__main__":
    init_db(app)
    print(f"Database initialized (backend={app.config['DB_BACKEND']}).")
