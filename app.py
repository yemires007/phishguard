import os
import random
import datetime

from flask import (
    Flask, render_template, request, jsonify, redirect, url_for, session
)
from werkzeug.utils import secure_filename
import bcrypt
import joblib
import pandas as pd

# Load environment variables from a local .env file if present.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from config import Config
from db import close_db, init_db, query_db, execute_db

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Close the DB connection at the end of every request.
app.teardown_appcontext(close_db)

# ---------------- ML MODELS (loaded once at startup) ----------------
MODEL_DIR = app.config["MODEL_DIR"]
model_link = joblib.load(os.path.join(MODEL_DIR, "phishing_link_cloud.pkl"))
# spam_model.pkl is a (TfidfVectorizer, classifier) tuple.
text_vectorizer, model_text = joblib.load(os.path.join(MODEL_DIR, "spam_model.pkl"))


# ---------------- URL FEATURE EXTRACTION + PREDICTION ----------------
# Feature order must match the model's training features.
LINK_FEATURES = [
    "UsingIP", "LongURL", "ShortURL", "Symbol@",
    "Redirecting//", "PrefixSuffix-", "SubDomains", "HTTPS",
]


def extract_url_features(url):
    host = url.split("//")[-1].split("/")[0]
    return {
        "UsingIP": 1 if any(c.isdigit() for c in host) else -1,
        "LongURL": 1 if len(url) > 75 else -1,
        "ShortURL": 1 if "bit.ly" in url or "tinyurl" in url else -1,
        "Symbol@": 1 if "@" in url else -1,
        "Redirecting//": 1 if "//" in url[8:] else -1,
        "PrefixSuffix-": 1 if "-" in host else -1,
        "SubDomains": 1 if url.count(".") > 2 else 0,
        "HTTPS": 1 if url.startswith("https://") else -1,
    }


def classify_url(url):
    """Return (verdict, risk_score, message) for a URL.

    The link model's classes are [-1, 1]: -1 = legitimate, 1 = phishing.
    """
    features = extract_url_features(url)
    df = pd.DataFrame([features], columns=LINK_FEATURES)
    prediction = model_link.predict(df)[0]

    verdict_map = {-1: "safe", 1: "phishing"}
    verdict = verdict_map.get(int(prediction), "unknown")
    risk_score = {"safe": 10, "phishing": 90}.get(verdict, 50)
    message = {
        "safe": "No obvious threats detected.",
        "phishing": "Potential phishing link detected.",
    }.get(verdict, "Unable to determine.")
    return verdict, risk_score, message


def classify_text(text):
    """Return (verdict, risk_score, message) for a text/email body."""
    features = text_vectorizer.transform([text])
    prediction = model_text.predict(features)[0]

    verdict_map = {0: "safe", 1: "phishing"}
    verdict = verdict_map.get(int(prediction), "unknown")
    risk_score = {"safe": 10, "phishing": 90}.get(verdict, 50)
    message = {
        "safe": "No obvious threats detected.",
        "phishing": "Potential spam/phishing text detected.",
    }.get(verdict, "Unable to determine.")
    return verdict, risk_score, message


# ---------------- FIRST PAGE ----------------
@app.route("/")
def home():
    return render_template("firstpage.html")


# ==== INDEX PAGE ====
@app.route("/index")
def index():
    return render_template("index.html")


# ===== VISITOR PAGE =====
@app.route("/index_visit")
def index_visit():
    return render_template("index_visit.html")


# ===== RESULT PAGE (logged-in users) =====
@app.route("/results", methods=["GET", "POST"])
def results():
    if request.method != "POST":
        return render_template("index.html")

    url = request.form.get("url")
    text = request.form.get("text")
    image = request.files.get("image_file")

    if url:
        input_type = "url"
    elif text:
        input_type = "text"
    elif image and image.filename:
        input_type = "image"
    else:
        return render_template("index.html", error="Please provide input")

    if input_type == "url":
        verdict, risk_score, message = classify_url(url)
    elif input_type == "text":
        verdict, risk_score, message = classify_text(text)
    else:  # image
        filename = secure_filename(image.filename)
        image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        verdict, risk_score, message = "suspicious", 50, "Image uploaded"

    # Save to database (user_id is None for visitors).
    user_id = session.get("user_id")
    execute_db(
        """INSERT INTO scans (user_id, url, type, verdict, risk_score, message, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (user_id, url, input_type, verdict, risk_score, message,
         datetime.datetime.now()),
    )

    result_data = {
        "verdict": verdict,
        "risk_score": risk_score,
        "message": message,
        "scanned_item": input_type,
    }
    return render_template("results.html", result=result_data)


# ===== RESULT PAGE (visitors, URL only) =====
@app.route("/result_visit", methods=["GET", "POST"])
def result_visit():
    if request.method != "POST":
        return render_template("index_visit.html")

    url = request.form.get("url")
    if not url:
        return render_template("index_visit.html", error="Please provide a URL")

    verdict, risk_score, message = classify_url(url)
    result_data = {
        "verdict": verdict,
        "risk_score": risk_score,
        "message": message,
        "scanned_item": "url",
    }
    return render_template("result_visit.html", result=result_data)


# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method != "POST":
        return render_template("register.html")

    data = request.get_json(silent=True) or {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not email or not password:
        return jsonify({"message": "Name, email and password are required"}), 400

    # Reject duplicate email up front for a clean error message.
    if query_db("SELECT id FROM users WHERE email = ?", (email,), one=True):
        return jsonify({"message": "Email already registered"}), 409

    user_id = random.randrange(3000, 4000)
    hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    execute_db(
        "INSERT INTO users (user_id, name, email, password) VALUES (?, ?, ?, ?)",
        (user_id, name, email, hashed_pw),
    )
    return jsonify({"message": "Registration successful!"}), 200


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method != "POST":
        return render_template("login.html")

    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")
    if not email or not password:
        return jsonify({"message": "Email and password are required"}), 400

    user = query_db(
        "SELECT id, password FROM users WHERE email = ?", (email,), one=True
    )
    if user and bcrypt.checkpw(password.encode("utf-8"), user[1].encode("utf-8")):
        session["user_id"] = user[0]
        session["user_email"] = email
        return jsonify({"message": "Login successful!"}), 200
    return jsonify({"message": "Invalid email or password"}), 401


# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")

    uid = session["user_id"]

    def count(where=""):
        sql = "SELECT COUNT(*) FROM scans WHERE user_id = ?" + where
        return query_db(sql, (uid,), one=True)[0]

    return render_template(
        "dashboard.html",
        total_scans=count(),
        safe_count=count(" AND verdict = 'safe'"),
        suspicious_count=count(" AND verdict = 'suspicious'"),
        phishing_count=count(" AND verdict = 'phishing'"),
    )


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# Ensure tables exist (works for both SQLite and MySQL).
init_db(app)


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)),
            debug=app.config["DEBUG"])
