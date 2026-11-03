import sqlite3
from flask import Blueprint, request, jsonify, render_template
from flask_login import UserMixin, login_required, logout_user, login_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db
from pathlib import Path
from pathlib import Path
from uuid import uuid4
import subprocess
import sys

main = Blueprint("main", __name__)

class User(UserMixin):
    def __init__(self, user_id, email, password_hash):
        self.id = user_id
        self.email = email
        self.password_hash = password_hash

    def get_byid(user_id):
        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()
        if user is None: return None

        return User(user_id=user['id'], email=user['email'], password_hash=user['password_hash'])

    def get_byemail(email):
        with get_db() as conn:
                user = conn.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,)
                ).fetchone()
        if user is None: return None

        return User(user_id=user['id'], email=user['email'], password_hash=user['password_hash'])

# Serve HTML pages
@main.route("/")
def home():
    return render_template("index.html")

@main.route("/login")
def login_page():
    return render_template("login.html")

@main.route("/resetPassword")
def resetPassword_page():
    return render_template("resetPassword.html")

@main.route("/register")
def register_page():
    return render_template("register.html")

@main.route("/profile")
@login_required
def profile_page():
    return render_template("profile.html")


# Register a new account
@main.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if not email or not isinstance(password, str):
        return jsonify({"error": "Email and password are required"}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must contain at least 8 characters"}), 400

    if "@" not in email:
        return jsonify({"error": "Invalid email address"}), 400

    hashed_password = generate_password_hash(password)

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (email, hashed_password)
            )

    except sqlite3.IntegrityError:
        return jsonify({"error": "Email already registered"}), 409

    return jsonify({"message": "Registration successful"}), 201


# Login
@main.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if not isinstance(password, str):
        return jsonify({"error": "Invalid email or password"}), 401

    user = User.get_byemail(email)

    if user is None or not check_password_hash(
        user.password_hash, password
    ):
        return jsonify({"error": "Invalid email or password"}), 401

    login_user(user)

    return jsonify({"message": "Login successful"}), 200

# Logout
@main.route("/api/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logged out"})


# Check logged-in user
@main.route("/api/me")
@login_required
def get_current_user():
    if not current_user.is_authenticated:
        return jsonify({"authenticated": False}), 401

    return jsonify({
        "authenticated": True,
        "id": current_user.id,
        "email": current_user.email
    })


# Delete Account
@main.route("/delete", methods=["POST"])
@login_required
def delete_account():
    user = current_user
    if user is None: return None

    with get_db() as conn:
        conn.execute("DELETE FROM users WHERE id = ? AND email = ? ",
                (user.id, user.email,))

    logout_user()

    return jsonify({"message": "Account deleted"})


# home page form
@main.route("/api/analyze", methods=["POST"])
def analyze():

    files = request.files.getlist("sample")

    job_id = uuid4().hex
    job_dir = Path("uploads") / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []

    for file in files:

        if not file.filename:
            continue

        extension = Path(file.filename).suffix.lower()

        if extension not in {".txt", ".docx"}:
            return jsonify({"error": "Unsupported file"}), 400

        # Unique filename prevents overwriting
        filename = f"{uuid4().hex}{extension}"
        filepath = job_dir / filename

        file.save(filepath)

        saved_files.append(str(filepath))


    # Start training in a separate process
    log_path = job_dir / "training.log"

    with open(log_path, "w", encoding="utf-8") as log:
        PYTHON_PATH = r"C:\Users\maka maka\qwen-rocm\Scripts\python.exe"

        subprocess.Popen(
            [
                PYTHON_PATH,
                "training_worker.py",
                job_id
            ],
            cwd=Path(__file__).resolve().parent,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True
        )

    return jsonify({
        "message": "Training started",
        "job_id": job_id,
        "file_count": len(saved_files)
    }), 202


@main.route("/api/generate", methods=["POST"])
def generate():
    return jsonify({"message" : "implement generate() funtion"})