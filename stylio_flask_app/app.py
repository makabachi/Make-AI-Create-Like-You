import os
import sqlite3
from flask import Blueprint, request, jsonify, render_template, current_app
from flask_login import UserMixin, login_required, logout_user, login_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db
from pathlib import Path
from uuid import uuid4
from models import User, WritingProfile, Generated
import shutil

main = Blueprint("main", __name__)
BASE_DIR = Path(__file__).resolve().parent

# Serve HTML pages
@main.route("/")
def main_page():
    return render_template("main.html")

@main.route("/analysis")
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
@main.route("/api/delete", methods=["DELETE"])
@login_required
def delete_account():
    try:
        user = current_user
        if user is None:
            return jsonify({"error": "Unauthorized"}), 401

        with get_db() as conn:
            profile = conn.execute("SELECT job_id, evaluation FROM writing_profiles WHERE user_id = ?", (user.id,)).fetchall()

            for job_id, evaluation in profile:
                job_dir = BASE_DIR / "trained_adapters" / str(job_id)
                evaluation_dir = BASE_DIR / "evaluation_results" / str(evaluation)

                if job_dir.exists():
                    shutil.rmtree(job_dir)
                
                    print(
                        f"Deleted model for {job_id}",
                        flush=True
                    )

                if evaluation_dir.exists():
                    evaluation_dir.unlink()
                    
                    print(
                        f"Deleted evaluation {evaluation}",
                        flush=True
                    )

            generated = conn.execute("SELECT generation_id FROM generated WHERE user_id = ?", (user.id,)).fetchall()

            for generation_id, evaluation in generated:
                text_dir = BASE_DIR / "trained_adapters" / str(generation_id)

                if text_dir.exists():
                    text_dir.unlink()
                
                    print(
                        f"Deleted text {generation_id}",
                        flush=True
                    )
            
            conn.execute("DELETE FROM writing_profiles WHERE user_id = ?", (user.id,))
            conn.execute("DELETE FROM generated WHERE user_id = ?", (user.id,))
            conn.execute("DELETE FROM users WHERE user_id = ? AND email = ? ",
                                (user.id, user.email,))
    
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
            SELECT profile_id, status, adapter_path, base_model
            FROM writing_profiles
            WHERE profile_id = ? AND user_id = ?
            """,
            (profile_id, current_user.id)
        ).fetchone()

    if profile is None:
        return jsonify({
            "error": "Profile not found"
        }), 404

    if profile["status"] in ("queued", "training"):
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

    UPLOAD_DIR = BASE_DIR / "uploads"

    job_id = uuid4().hex
    job_dir = UPLOAD_DIR / job_id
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
    
    # mark as training/queued
    with get_db() as conn:

        cursor = conn.execute(
            """
            UPDATE writing_profiles
            SET job_id = ?,
                base_model = ?,
                status = 'queued',
                queued_at = STRFTIME('%Y-%m-%d %H:%M:%f', 'now'),
                learning_rate = ?,
                epochs = ?
            WHERE profile_id = ?
            AND user_id = ?
            AND status NOT IN ('queued', 'training')
            """,
            (
                job_id,
                "mistralai/Mistral-7B-Instruct-v0.2",
                learning_rate,
                epochs,
                profile_id,
                current_user.id
            )
        )

        if cursor.rowcount != 1:
            return jsonify({
                "error": "Training already started"
            }), 409

    return jsonify({
        "message": "Training queued",
        "job_id": job_id,
        "profile_id": profile_id,
        "status": "queued"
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
            SELECT profile_id, adapter_path, base_model, status
            FROM writing_profiles
            WHERE profile_id = ? AND user_id = ?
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
                (user_id, profile_id, prompt, status, queued_at)
            VALUES (?, ?, ?, 'queued', STRFTIME('%Y-%m-%d %H:%M:%f', 'now'))
        """, (current_user.id, profile_id, prompt))

        generated_id = cursor.lastrowid

    return jsonify({
        "message": "Generation started",
        "generated_id": generated_id,
        "status": "processing"
    }), 202


@main.route("/api/profile/<generated_id>", methods=["GET"])
@login_required
def getGeneratedText(generated_id):
    try:
        item = Generated.get_byID(generated_id, current_user.id)
        if not item:
            return jsonify({"error" : "Generated text not found"}), 404

        text = item.get_generatedText()

        if item.profile_id:
            profileName = WritingProfile.get_profileName(current_user.id, item.profile_id)

        if item.prompt and text and item.evaluation_result and profileName:
            return jsonify({"prompt":item.prompt,"text" : text, "evaluation_result": item.evaluation_result, "profile_name": profileName}), 200
        elif item.prompt and profileName:
            return jsonify({"prompt":item.prompt,"text" : "No data generated", "profile_name": profileName}), 200
        elif profileName:
            return jsonify({"text" : "No data generated", "profile_name": profileName}), 200
        else:
            return jsonify({"text" : "No data generated"}), 200

    except FileNotFoundError:
        return jsonify({"error":"Generated file not found"}), 404
                
    except Exception as e:
        print(e)
        return jsonify({"error" : "Internal server error"}), 500

@main.route("/api/profile/<int:profile_id>/status", methods=["GET"])
@login_required
def getTrainingStatus(profile_id):
    try:
        item = WritingProfile.get_status(current_user.id, profile_id)
        if not item:
            return jsonify({"error" : "status not found"}), 404

        return jsonify({"status" : item}), 200
    
    except Exception as e:
        return jsonify({"error" : str(e)}), 500


@main.route("/api/generate/<int:generated_id>/status", methods=["GET"])
@login_required
def getGenerateStatus(generated_id):
    try:
        item = Generated.get_status(current_user.id, generated_id)
        if not item:
            return jsonify({"error" : "status not found"}), 404

        return jsonify({"status" : item}), 200
    
    except Exception as e:
        return jsonify({"error" : str(e)}), 500



@main.route("/api/profile/delete", methods=["DELETE"])
@login_required
def deleteWritingProfile():
    try: 
        data = request.get_json()
        deleteIDs = data.get('ids', [])
        if not deleteIDs:
            return jsonify({"error": "No IDs provided for deletion"}), 400
        
        placeholder = ','.join(['?'] * len(deleteIDs))
        query = f"DELETE FROM writing_profiles WHERE profile_id IN ({placeholder})"

        with get_db() as conn:
            rows = conn.execute("SELECT job_id, evaluation FROM writing_profiles WHERE profile_id IN ({})".format(placeholder), deleteIDs).fetchall()

            for job_id, evaluation in rows:
                job_dir = BASE_DIR / "trained_adapters" / str(job_id)
                evaluation_dir = BASE_DIR / "evaluation_results" / str(evaluation)
                upload_dir = BASE_DIR / "uploads" / str(job_id)

                if job_dir.exists():
                    shutil.rmtree(job_dir)
                
                    print(
                        f"Deleted model for {job_id}",
                        flush=True
                    )

                if evaluation_dir.exists():
                    evaluation_dir.unlink()
                    
                    print(
                        f"Deleted evaluation {evaluation}",
                        flush=True
                    )

                if upload_dir.exists():
                    shutil.rmtree(upload_dir)
                    
                    print(
                        f"Deleted uploads for {job_id}",
                        flush=True
                    )
                    

            conn.execute(query, deleteIDs)

        return jsonify({"message" : "Delete successful"}), 200
    
    except Exception as e:
        print(e)
        return jsonify({"error" : "Internal server error"}), 500


@main.route("/api/history/delete", methods=["DELETE"])
@login_required
def deleteHistory():
    try: 
        data = request.get_json()
        deleteIDs = data.get('ids', [])
        if not deleteIDs:
            return jsonify({"error": "No IDs provided for deletion"}), 400
        
        placeholder = ','.join(['?'] * len(deleteIDs))
        query = f"DELETE FROM generated WHERE generation_id IN ({placeholder})"

        with get_db() as conn:
            rows = conn.execute("SELECT generated FROM generated WHERE generation_id IN ({})".format(placeholder), deleteIDs).fetchall()

            for generated in rows:
                if generated['generated']:
                    try:
                        os.remove(generated['generated'])
                    except OSError as e:
                        print("Error: ", e.strerror)
                    

            conn.execute(query, deleteIDs)

        return jsonify({"message" : "Delete successful"}), 200
    
    except Exception as e:
        print(e)
        return jsonify({"error" : "Internal server error"}), 500