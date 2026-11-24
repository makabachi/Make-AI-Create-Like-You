from io import BytesIO
import sqlite3

import pytest
from flask import Flask
from flask_login import LoginManager

from app import main 
from db import init_db, get_db
from models import User


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        SECRET_KEY="test-only-not-a-production-secret",
        DB_PATH=str(tmp_path / "stylio_test.sqlite3"),
    )
    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.get_byid(int(user_id))

    app.register_blueprint(main)
    with app.app_context():
        init_db()

    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def registered_client(client):
    response = client.post(
        "/api/register",
        json={"email": "123@123.com", "password": "12345678"},
    )
    assert response.status_code == 201, response.get_json()
    return client


@pytest.fixture
def logged_in_client(registered_client):
    response = registered_client.post(
        "/api/login",
        json={"email": "123@123.com", "password": "12345678"},
    )
    assert response.status_code == 200, response.get_json()
    return registered_client


def create_profile(client, name="Academic Writing"):
    response = client.post("/api/profiles", json={"name": name})
    assert response.status_code == 201, response.get_json()
    return response.get_json()["profile_id"]


def test_User_Registration(registered_client):
    with registered_client.application.app_context():
        user = get_db().execute(
            "SELECT email, password_hash FROM users WHERE email = ?",
            ("123@123.com",),
        ).fetchone()
    assert user is not None
    assert user["email"] == "123@123.com"
    assert user["password_hash"] != "12345678"


def test_Login_Success(registered_client):
    good = registered_client.post(
        "/api/login", json={"email": "123@123.com", "password": "12345678"}
    )
    assert good.status_code == 200


def test_Login_Failed(registered_client):
    bad = registered_client.post(
        "/api/login", json={"email": "123@123.com", "password": "WrongPass"}
    )
    assert bad.status_code == 401


def test_Profile_Creation(logged_in_client):
    profile_id = create_profile(logged_in_client)
    with logged_in_client.application.app_context():
        with get_db() as conn:
            row = conn.execute(
                "SELECT name, status, user_id FROM writing_profiles WHERE profile_id  = ?", (profile_id,)
            ).fetchone()
            owner = conn.execute("SELECT user_id FROM users WHERE email=?", ("123@123.com",)).fetchone()
    assert row["name"] == "Academic Writing"
    assert row["status"] == "not_trained"
    assert row["user_id"] == owner["user_id"]


def test_Reject_Empty_Profile_Name(logged_in_client):
    response = logged_in_client.post("/api/profiles", json={"name": "   "})
    assert response.status_code == 400


def test_Training_Request_Queues(logged_in_client):
    profile_id = create_profile(logged_in_client)
    response = logged_in_client.post(
        f"/api/profiles/{profile_id}/train",
        data={
            "learning_rate": "0.0001",
            "epochs": "7",
            "sample": (BytesIO(b"Writing sample text."), "sample.txt"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 202, response.get_json()
    assert response.get_json()["profile_id"] == profile_id
    with logged_in_client.application.app_context():
        with get_db() as conn:
            row = conn.execute(
                "SELECT status, learning_rate, epochs, job_id FROM writing_profiles WHERE profile_id=?",
                (profile_id,),
            ).fetchone()
    assert row["status"] == "queued"
    assert row["learning_rate"] == pytest.approx(0.0001)
    assert row["epochs"] == 7
    assert row["job_id"] != None


def test_Retraining_Existing_Profile(logged_in_client):
    profile_id = create_profile(logged_in_client)
    with logged_in_client.application.app_context():
        with get_db() as conn:
            conn.execute("UPDATE writing_profiles SET status='ready' WHERE profile_id=?", (profile_id,))
            before = conn.execute("SELECT COUNT(*) FROM writing_profiles").fetchone()[0]
    response = logged_in_client.post(
        f"/api/profiles/{profile_id}/train",
        data={"sample": (BytesIO(b"More writing"), "more.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 202, response.get_json()
    with logged_in_client.application.app_context():
        with get_db() as conn:
            after = conn.execute("SELECT COUNT(*) FROM writing_profiles").fetchone()[0]
    assert after == before


def test_Reject_Queued_Training_Request(logged_in_client):
    profile_id = create_profile(logged_in_client)
    with logged_in_client.application.app_context():
        with get_db() as conn:
            conn.execute("UPDATE writing_profiles SET status='queued' WHERE profile_id=?", (profile_id,))
    response = logged_in_client.post(f"/api/profiles/{profile_id}/train")
    assert response.status_code == 409


def test_Reject_Invalid_Training_Parameters(logged_in_client):
    profile_id = create_profile(logged_in_client)
    response = logged_in_client.post(
        f"/api/profiles/{profile_id}/train",
        data={"epochs": "0.2"},
    )
    assert response.status_code == 400


def test_Generation_Requires_Ready_Profile(logged_in_client):
    profile_id = create_profile(logged_in_client)
    response = logged_in_client.post(
        "/api/generate", data={"profile_id": str(profile_id), "prompt": "Hello"}
    )
    assert response.status_code == 409


def test_Generation_Request_Queues(logged_in_client):
    profile_id = create_profile(logged_in_client)
    with logged_in_client.application.app_context():
        with get_db() as conn:
            conn.execute(
                "UPDATE writing_profiles SET status='ready', adapter_path='mock/adapter', "
                "base_model='mock/base' WHERE profile_id=?", (profile_id,)
            )
    response = logged_in_client.post(
        "/api/generate", data={"profile_id": str(profile_id), "prompt": "Write a poem"}
    )
    assert response.status_code == 202, response.get_json()
    generation_id = response.get_json()["generated_id"]
    with logged_in_client.application.app_context():
        with get_db() as conn:
            row = conn.execute("SELECT * FROM generated WHERE generation_id=?", (generation_id,)).fetchone()
    assert row is not None
    assert row["prompt"] == "Write a poem"
    assert row["status"] == "queued"
