import sqlite3

DB_PATH = "database.db"  # Replace with your actual DB_PATH

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

profiles = conn.execute("""
    SELECT id, user_id, name, job_id, status, adapter_path
    FROM writing_profiles
""").fetchall()

for profile in profiles:
    print(dict(profile))

conn.close()
