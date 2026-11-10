from flask_login import UserMixin

from db import get_db
from datetime import date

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

class WritingProfile:
    def __init__(self, id, user_id, name, job_id, adapter_path, base_model, status, created_at):
        self.id = id
        self.user_id = user_id
        self.name = name
        self.job_id = job_id
        self.adapter_path = adapter_path
        self.base_model = base_model
        self.status = status
        self.created_at = created_at


    def get_forDashboard(uid):
        conn = get_db()
        profiles= conn.execute("SELECT id, user_id, name, status, created_at FROM writing_profiles WHERE user_id = ?", (uid, )).fetchall()

        return [WritingProfile(id=p[0], user_id=p[1], name=p[2], job_id=None, adapter_path=None, base_model=None, status=p[3], created_at=p[4],) for p in profiles]


class Generated:
    def __init__(self, id, user_id, writingProfile_id, prompt, generated_path, status, created_at):
        self.id = id
        self.user_id = user_id
        self.writingProfile_id = writingProfile_id
        self.prompt = prompt
        self.generated_path = generated_path
        self.status = status
        self.created_at = created_at

    def get_forDashboard(uid):
        conn = get_db()
        items = conn.execute("SELECT id, user_id, writingProfile_id, prompt, status, created_at FROM generated WHERE user_id = ?", (uid, )).fetchall()

        return [Generated(id=g[0], user_id=g[1], writingProfile_id=g[2], prompt=g[3], generated_path=None, status=g[4], created_at=g[5],) for g in items]

    def get_byID(genID, uid):
        conn = get_db()
        row = conn.execute("SELECT id, user_id, writingProfile_id, prompt, generated, status, created_at FROM generated WHERE id = ? AND user_id = ?", (genID, uid, )).fetchone()
        if not row: return None

        return Generated(row['id'], row['user_id'], row['writingProfile_id'], row['prompt'], row['generated'], row['status'], row['created_at'])
        

    def get_generatedText(self):
        if self.generated_path is None:
            return None
        try:
            with open(self.generated_path, 'r', encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return "Generated file not found"