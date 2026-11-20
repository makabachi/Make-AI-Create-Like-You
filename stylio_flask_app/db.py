import sqlite3
from flask import current_app

# Database connection
def get_db():
    conn = sqlite3.connect(current_app.config['DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Create a users table if it doesn't already exist
def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)

# schema definition and other table creation logic ↓
        conn.execute("""
            CREATE TABLE IF NOT EXISTS writing_profiles (
                profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,

                job_id TEXT UNIQUE,
                adapter_path TEXT,
                base_model TEXT,
                status TEXT NOT NULL DEFAULT 'not_trained'
                    CHECK (status IN ('not_trained', 'queued', 'training', 'ready', 'failed')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                queued_at TIMESTAMP,
                learning_rate REAL DEFAULT 0.0001,
                epochs INTEGER DEFAULT 7,
                evaluation TEXT,

                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS generated (
                generation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                profile_id INTEGER NOT NULL,

                prompt TEXT NOT NULL,
                generated TEXT,
                status TEXT NOT NULL DEFAULT 'processing'
                    CHECK (status IN ('processing', 'queued', 'ready', 'failed')),

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                queued_at TIMESTAMP,
                evaluation_result TEXT,

                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
                    ON DELETE CASCADE,

                FOREIGN KEY (profile_id)
                    REFERENCES writing_profiles(profile_id)
                    ON DELETE CASCADE
            )
        """)

        conn.commit()

