# PhishGuard

A Flask web app that detects phishing **links**, spam/phishing **text**, and
accepts **image** uploads. It uses two scikit-learn models (a RandomForest for
URLs and a TF-IDF + Naive Bayes pipeline for text) and stores scan history per
user.

## Project layout

```
app.py            # Flask app: routes, model loading, prediction
config.py         # Configuration from environment variables
db.py             # Backend-agnostic DB layer (SQLite or MySQL)
database.py       # `python database.py` -> create tables manually
wsgi.py           # Production entry point (waitress)
models/           # Trained .pkl models + datasets
templates/        # HTML pages
static/           # CSS + uploads/
requirements.txt
.env.example      # Copy to .env and edit
```

## Quick start (local, SQLite — no database server needed)

```bash
# 1. Create & activate a virtualenv, then install deps
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux
pip install -r requirements.txt

# 2. Configure
copy .env.example .env         # Windows  (cp on macOS/Linux)
#   set FLASK_SECRET_KEY to a long random value

# 3. Run (development)
python app.py
# open http://127.0.0.1:5000
```

Tables are created automatically on first run (`phishguard.db`).

## Running in production

Use the bundled WSGI server (waitress, cross-platform):

```bash
python wsgi.py                                  # reads PORT env (default 8000)
# or:
waitress-serve --listen=0.0.0.0:8000 wsgi:app
# Linux alternative:
gunicorn --bind 0.0.0.0:8000 wsgi:app
```

Always set these in the environment for production:

| Variable           | Purpose                                              |
| ------------------ | ---------------------------------------------------- |
| `FLASK_SECRET_KEY` | Stable session signing key (required)                |
| `FLASK_DEBUG`      | Leave `false` in production                          |
| `DB_BACKEND`       | `sqlite` (default) or `mysql`                        |
| `PORT`             | Port to listen on                                    |

## Using MySQL instead of SQLite

Set `DB_BACKEND=mysql` and the `MYSQL_*` variables in `.env`, create the
database (`CREATE DATABASE phishguard;`), then run `python database.py` to
create the tables. Requires `mysql-connector-python` (already in
`requirements.txt`).
