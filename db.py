"""Database access layer.

Backend-agnostic helpers that work with SQLite (default, zero-setup) or
MySQL, selected via the DB_BACKEND config. Application code writes SQL with
`?` placeholders; for MySQL they are translated to `%s` automatically.
"""
from flask import current_app, g

# ---- Schema (per backend, because AUTOINCREMENT syntax differs) ----
_SQLITE_SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER UNIQUE,
        name        TEXT,
        email       TEXT UNIQUE NOT NULL,
        password    TEXT NOT NULL,
        created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scans (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER,
        url         TEXT,
        type        TEXT,
        verdict     VARCHAR(50),
        risk_score  INTEGER,
        message     TEXT,
        timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
]

_MYSQL_SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id          INT AUTO_INCREMENT PRIMARY KEY,
        user_id     INT UNIQUE,
        name        VARCHAR(255),
        email       VARCHAR(255) UNIQUE NOT NULL,
        password    VARCHAR(255) NOT NULL,
        created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scans (
        id          INT AUTO_INCREMENT PRIMARY KEY,
        user_id     INT,
        url         TEXT,
        type        TEXT,
        verdict     VARCHAR(50),
        risk_score  INT,
        message     TEXT,
        timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
]


def get_db():
    """Return a per-request DB connection, opening one if needed."""
    if "db" not in g:
        backend = current_app.config["DB_BACKEND"]
        if backend == "mysql":
            import mysql.connector

            g.db = mysql.connector.connect(
                host=current_app.config["MYSQL_HOST"],
                port=current_app.config["MYSQL_PORT"],
                user=current_app.config["MYSQL_USER"],
                password=current_app.config["MYSQL_PASSWORD"],
                database=current_app.config["MYSQL_DB"],
            )
            g.db_backend = "mysql"
        else:
            import sqlite3

            g.db = sqlite3.connect(current_app.config["SQLITE_PATH"])
            g.db.row_factory = sqlite3.Row
            g.db_backend = "sqlite"
    return g.db


def close_db(exception=None):
    """Teardown handler: close the request's DB connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _translate(sql):
    """SQLite uses '?' placeholders; MySQL uses '%s'."""
    if g.get("db_backend") == "mysql":
        return sql.replace("?", "%s")
    return sql


def query_db(sql, args=(), one=False):
    """Run a SELECT and return all rows (or the first row if one=True)."""
    db = get_db()
    cur = db.cursor()
    cur.execute(_translate(sql), args)
    rows = cur.fetchall()
    cur.close()
    if one:
        return rows[0] if rows else None
    return rows


def execute_db(sql, args=()):
    """Run an INSERT/UPDATE/DELETE, commit, and return lastrowid."""
    db = get_db()
    cur = db.cursor()
    cur.execute(_translate(sql), args)
    db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id


def init_db(app):
    """Create tables if they do not exist."""
    with app.app_context():
        backend = app.config["DB_BACKEND"]
        schema = _MYSQL_SCHEMA if backend == "mysql" else _SQLITE_SCHEMA
        db = get_db()
        cur = db.cursor()
        for stmt in schema:
            cur.execute(stmt)
        db.commit()
        cur.close()
        close_db()
