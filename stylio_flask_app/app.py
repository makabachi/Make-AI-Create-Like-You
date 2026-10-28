import os
import sqlite3

from flask import Flask, request, jsonify, session, redirect, send_from_directory, render_template
from flask_login import LoginManager, UserMixin, login_required, logout_user, login_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, template_folder="templates", static_folder="static")

# Generate a secret once and store it in an environment variable.
app.secret_key = os.getenv("FLASK_SECRET_KEY")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

DB_PATH = os.path.join(app.root_path, "database.db")

login_manager = LoginManager()
login_manager.init_app(app)


# Database connection
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# Create a users table if it doesn't already exist
def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)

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


@login_manager.user_loader
def load_user(user_id):
    return User.get_byid(user_id)

# Serve HTML pages
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/login")
def login_page():
    return render_template("login.html")

@app.route("/resetPassword")
def resetPassword_page():
    return render_template("resetPassword.html")

@app.route("/register")
def register_page():
    return render_template("register.html")

@app.route("/profile")
@login_required
def profile_page():
    return render_template("profile.html")


# Register a new account
@app.route("/api/register", methods=["POST"])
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
@app.route("/api/login", methods=["POST"])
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
@app.route("/api/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logged out"})


# Check logged-in user
@app.route("/api/me")
@login_required
def get_current_user():
    # user_id = session.get("user_id")

    # if user_id is None:
    #     return jsonify({"authenticated": False}), 401

    # with get_db() as conn:
    #     user = conn.execute(
    #         "SELECT id, email FROM users WHERE id = ?",
    #         (user_id,)
    #     ).fetchone()

    # if user is None:
    #     session.clear()
    #     return jsonify({"authenticated": False}), 401
    if not current_user.is_authenticated:
        return jsonify({"authenticated": False}), 401

    return jsonify({
        "authenticated": True,
        "id": current_user.id,
        "email": current_user.email
    })


# Delete Account
@app.route("/delete", methods=["POST"])
@login_required
def delete_account():
    user = current_user
    if user is None: return None

    with get_db() as conn:
        conn.execute("DELETE FROM users WHERE id = ? AND email = ? ",
                (user.id, user.email,))

    logout_user()

    return jsonify({"message": "Account deleted"})


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
