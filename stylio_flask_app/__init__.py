
import os
from flask import Flask
from flask_login import LoginManager
from dotenv import load_dotenv

load_dotenv()
login_manager = LoginManager()

def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")

    app.secret_key = os.getenv("FLASK_SECRET_KEY")
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        DB_PATH = os.path.join(app.root_path, "database.db")
    )

    from db import init_db
    with app.app_context():
        init_db()

    login_manager.init_app(app)
    login_manager.login_view = "main.login_page"
    login_manager.login_message = "Please login to access this page."

    from app import User, main
    @login_manager.user_loader
    def load_user(user_id):
        return User.get_byid(user_id)

    app.register_blueprint(main)

    return app