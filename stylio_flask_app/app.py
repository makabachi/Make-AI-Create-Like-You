import sqlite3
from flask import Blueprint, request, jsonify, render_template, current_app
from flask_login import UserMixin, login_required, logout_user, login_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db
from pathlib import Path
from uuid import uuid4
import subprocess
from models import User, WritingProfile, Generated

main = Blueprint("main", __name__)

# Serve HTML pages
@main.route("/")
def home():
    if current_user.is_authenticated:
        profiles = WritingProfile.get_forDashboard(current_user.id)
        return render_template("index.html", profiles=profiles)
    else:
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
    profiles = WritingProfile.get_forDashboard(current_user.id)
    generatedList = Generated.get_forDashboard(current_user.id)
    return render_template("profile.html", profiles=profiles, generated=generatedList)

@main.route("/api/profiles", methods=["POST"])
@login_required
def create_profile():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()

    if not name:
        return jsonify({"error": "Profile name required"}), 400

    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO writing_profiles (user_id, name)
            VALUES (?, ?)
            """,
            (current_user.id, name)
        )

        profile_id = cursor.lastrowid

    return jsonify({
        "profile_id": profile_id,
        "name": name
    }), 201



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
    try:
        logout_user()
        return jsonify({"message": "Logged out"}), 200
    except Exception as e:
        return jsonify({"error": "Failed to log out","details": str(e)}), 500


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
@main.route("/api/delete", methods=["POST"])
@login_required
def delete_account():
    try:
        user = current_user
        if user is None: return None

        # FIX!! delete user info from all tables 
        with get_db() as conn:
            conn.execute("DELETE FROM users WHERE id = ? AND email = ? ",
                    (user.id, user.email,))
            conn.execute("DELETE FROM writing_profiles WHERE user_id = ?", (user.id,))
            conn.execute("DELETE FROM generated WHERE user_id = ?", (user.id,))

        logout_user()

        return jsonify({"message": "Account deleted"}), 200
    except sqlite3.Error:
        return jsonify({"error": "Database error occurred while deleting account"}), 500
    except:
        return jsonify({"error":"Internal server error"}), 500


# home page form
@main.route("/api/profiles/<int:profile_id>/train", methods=["POST"])
@login_required
def train(profile_id):
    with get_db() as conn:
        profile = conn.execute(
            """
            SELECT id, status
            FROM writing_profiles
            WHERE id = ? AND user_id = ?
            """,
            (profile_id, current_user.id)
        ).fetchone()

    if profile is None:
        return jsonify({
            "error": "Profile not found"
        }), 404

    if profile["status"] == "training":
        return jsonify({
            "error": "This profile is already training"
        }), 409

    # training parameters
    try:
        learning_rate = float(
            request.form.get("learning_rate", 0.0001)
        )
        epochs = int(
            request.form.get("epochs", 5)
        )
    except (TypeError, ValueError):
        return jsonify({
            "error": "Invalid training parameters"
        }), 400

    # upload files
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

    if not saved_files:
        return jsonify({"error": "No text provided"}), 400
    
    # mark as training
    with get_db() as conn:

        cursor = conn.execute(
            """
            UPDATE writing_profiles
            SET job_id = ?,
                base_model = ?,
                status = 'training',
                adapter_path = NULL
            WHERE id = ?
              AND user_id = ?
              AND status != 'training'
            """,
            (
                job_id,
                "mistralai/Mistral-7B-Instruct-v0.2",
                profile_id,
                current_user.id
            )
        )

        if cursor.rowcount != 1:
            return jsonify({
                "error": "Training already started"
            }), 409


    # Start training in a separate process
    python_path = r"C:\Users\maka maka\qwen-rocm\Scripts\python.exe"

    base_dir = Path(__file__).resolve().parent

    db_path = str(
        Path(current_app.config["DB_PATH"]).resolve()
    )

    log_path = job_dir / "training.log"

    try:
        with open(log_path, "w", encoding="utf-8") as log:
            subprocess.Popen(
                [
                    python_path,
                    str(base_dir / "training_worker.py"),
                    job_id,
                    db_path,
                    str(profile_id),
                    str(learning_rate),
                    str(epochs)
                ],
                cwd=base_dir,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True
            )

    except OSError:
        # If training cannot start, update database
        with get_db() as conn:
            conn.execute(
                """
                UPDATE writing_profiles
                SET status = 'failed'
                WHERE id = ? AND job_id = ?
                """,
                (profile_id, job_id)
            )

        return jsonify({
            "error": "Failed to start training"
        }), 500

    return jsonify({
        "message": "Training started",
        "job_id": job_id,
        "profile_id": profile_id,
        "file_count": len(saved_files)
    }), 202

@main.route("/api/generate", methods=["POST"])
@login_required
def generate():
    prompt = request.form.get("prompt", "").strip()

    try:
        profile_id = int(request.form.get("profile_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Profile ID required"}), 400


    if not prompt:
        return jsonify({"error": "Prompt required"}), 400

    # Find the saved writing profile
    with get_db() as conn:
        profile = conn.execute("""
            SELECT id, adapter_path, base_model, status
            FROM writing_profiles
            WHERE id = ? AND user_id = ?
        """, (profile_id, current_user.id)).fetchone()

        if profile is None:
            return jsonify({"error": "Profile not found"}), 404

        if (
            profile["status"] != "ready"
            or not profile["adapter_path"]
            or not profile["base_model"]
        ):
            return jsonify({
                "error": "Profile is not ready for generation"
            }), 409

        # Create generation record
        cursor = conn.execute("""
            INSERT INTO generated
                (user_id, writingProfile_id, prompt, status)
            VALUES (?, ?, ?, 'processing')
        """, (current_user.id, profile_id, prompt))

        generated_id = cursor.lastrowid

    # Start generation in another Python process
    python_path = r"C:\Users\maka maka\qwen-rocm\Scripts\python.exe"
    base_dir = Path(__file__).resolve().parent
    db_path = str(Path(current_app.config["DB_PATH"]).resolve())

    log_dir = base_dir / "generation_logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    log_path = log_dir / f"{generated_id}.log"

    try:
        with open(log_path, "w", encoding="utf-8") as log:
            subprocess.Popen(
                [
                    python_path,
                    str(base_dir / "generate.py"),
                    str(generated_id),
                    db_path
                ],
                cwd=base_dir,
                stdout=log,
                stderr=subprocess.STDOUT
            )

    except OSError:
        with get_db() as conn:
            conn.execute("""
                UPDATE generated
                SET status = 'failed'
                WHERE id = ?
            """, (generated_id,))

        return jsonify({
            "error": "Failed to start generation"
        }), 500

    return jsonify({
        "message": "Generation started",
        "generated_id": generated_id,
        "status": "processing"
    }), 202


@main.route("/profile/<generated_id>", methods=["GET"])
@login_required
def getGeneratedText(generated_id):
    try:
        item = Generated.get_byID(generated_id, current_user.id)
        if not item:
            return jsonify({"error" : "Generated text not found"}), 404

        text = item.get_generatedText()
        
        if item.prompt and text:
            return jsonify({"prompt":item.prompt,"text" : text}), 200
        elif item.prompt:
            return jsonify({"prompt":item.prompt,"text" : "No data generated"}), 200
        else:
            return jsonify({"text" : "No data generated"}), 200
                
    except Exception as e:
        print(e)
        return jsonify({"error" : "Internal server error"}), 500


@main.route("/profile/delete", methods=["POST"])
@login_required
def deleteWritingProfile():
    try: 
        data = request.get_json()
        deleteIDs = [id for id in data.get('ids')]
        placeholder = ','.join(['?'] * len(deleteIDs))
        query = f"DELETE FROM writing_profiles WHERE id IN ({placeholder})"

        print(deleteIDs)
        with get_db() as conn:
            conn.execute(query, deleteIDs)
        return jsonify({"message" : "Delete successful"})
    except Exception as e:
        print(e)
        return jsonify({"error" : "Internal server error"}), 500