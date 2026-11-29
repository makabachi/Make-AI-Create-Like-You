
import sqlite3
import subprocess
import threading
import shutil
import sys

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

PYTHON_PATH = sys.executable

POLL_INTERVAL = 2


def get_next_task(db_path):
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute("BEGIN IMMEDIATE")

        task = conn.execute("""
            SELECT task_type, task_id, queued_at
            FROM (
                SELECT
                    'training' AS task_type,
                    profile_id AS task_id,
                    queued_at
                FROM writing_profiles
                WHERE status = 'queued'

                UNION ALL

                SELECT
                    'generation' AS task_type,
                    generation_id AS task_id,
                    queued_at
                FROM generated
                WHERE status = 'queued'
            )
            ORDER BY
                queued_at ASC,
                task_type ASC,
                task_id ASC
            LIMIT 1
        """).fetchone()

        if task is None:
            conn.commit()
            return None

        task = dict(task)

        if task["task_type"] == "training":

            profile = conn.execute("""
                SELECT job_id, learning_rate, epochs, adapter_path
                FROM writing_profiles
                WHERE profile_id = ?
            """, (task["task_id"],)).fetchone()


            if profile is None or not profile["job_id"]:
                conn.execute("""
                    UPDATE writing_profiles
                    SET status = 'failed'
                    WHERE profile_id = ?
                    """, (task["task_id"],))

                conn.commit()
                return None

            task["job_id"] = profile["job_id"]
            task["learning_rate"] = profile["learning_rate"]
            task["epochs"] = profile["epochs"]
            task["previous_adapter"] = profile["adapter_path"]

            conn.execute("""
                UPDATE writing_profiles
                SET status = 'training'
                WHERE profile_id = ?
                  AND status = 'queued'
                """, (task["task_id"],))

        else:
            conn.execute("""
                UPDATE generated
                SET status = 'processing'
                WHERE generation_id = ?
                  AND status = 'queued'
                """, (task["task_id"],))

        conn.commit()
        return task

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def execute_task(task, db_path):
    task_type = task["task_type"]
    task_id = task["task_id"]

    if task_type == "training":

        command = [
            PYTHON_PATH,
            str(BASE_DIR / "clean_data.py"),
            task["job_id"],
            str(db_path),
            str(task_id),
            str(task["learning_rate"]),
            str(task["epochs"]),
            task["previous_adapter"] or ""
        ]

        table = "writing_profiles"
        active_status = "training"
        primary_key = "profile_id"

    else:

        command = [
            PYTHON_PATH,
            str(BASE_DIR / "generator.py"),
            str(task_id),
            str(db_path)
        ]

        table = "generated"
        active_status = "processing"
        primary_key = "generation_id"

    log_dir = BASE_DIR / "queue_logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / (
        f"{task_type}_{task_id}.log"
    )

    print(
        f"[QUEUE] Starting {task_type} task {task_id}",
        flush=True
    )

    with open(log_file, "a", encoding="utf-8") as log:
        result = subprocess.run(
            command,
            cwd=BASE_DIR,
            stdout=log,
            stderr=subprocess.STDOUT
        )

    with sqlite3.connect(db_path, timeout=30) as conn:
        row = conn.execute(
            f"SELECT status FROM {table} WHERE {primary_key} = ?",
            (task_id,)
        ).fetchone()

        if row is None:
            print(
                f"[QUEUE] Task {task_id} was deleted",
                flush=True
            )
            return

        if result.returncode == 0 and row[0] == "ready":
            print(
                f"[QUEUE] {task_type} {task_id} completed",
                flush=True
            )
            return

        conn.execute(
            f"""
            UPDATE {table}
            SET status = 'failed'
            WHERE {primary_key} = ?
              AND status = ?
            """,
            (task_id, active_status)
        )

        print(
            f"[QUEUE] {task_type} {task_id} failed. "
            f"Check {log_file}",
            flush=True
        )

def run_queue(db_path, stop_event=None):
    db_path = Path(db_path).resolve()

    if stop_event is None:
        stop_event = threading.Event()

        main_id = []

    # Mark interrupted tasks as failed
    with sqlite3.connect(db_path, timeout=30) as conn:
        conn.execute("""
            UPDATE writing_profiles
            SET status = 'failed'
            WHERE status = 'training'
        """)

        failed = conn.execute("SELECT profile_id FROM writing_profiles WHERE status = 'failed'").fetchall()

        main_id = [row[0] for row in failed]

        conn.execute("""
            UPDATE generated
            SET status = 'failed'
            WHERE status = 'processing'
        """)

        failed = conn.execute("SELECT generation_id FROM generated WHERE status = 'failed'").fetchall()

        
        main_id += [row[0] for row in failed]

    # remove duplicate id
    main_id = list(set(main_id))

    for job_id in main_id:
        job_dir = BASE_DIR / "uploads" / str(job_id)

        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=True)

            print(
                f"[QUEUE] Deleted uploads for {job_id}",
                flush=True
            )

    print("[QUEUE] GPU started", flush=True)
    print(f"[QUEUE] Database: {db_path}", flush=True)

    while not stop_event.is_set():

        try:
            task = get_next_task(db_path)

            if task is None:
                stop_event.wait(POLL_INTERVAL)
                continue

            try:
                execute_task(task, db_path)

            except Exception as error:
                print(
                    f"[QUEUE] Execution error: {error}",
                    flush=True
                )

                try:
                    if task["task_type"] == "training":
                        table = "writing_profiles"
                        active_status = "training"
                        primary_key = "profile_id"
                    else:
                        table = "generated"
                        active_status = "processing"
                        primary_key = "generation_id"

                    with sqlite3.connect(db_path, timeout=30) as conn:
                        conn.execute(
                            f"""
                            UPDATE {table}
                            SET status = 'failed'
                            WHERE {primary_key} = ?
                            AND status = ?
                            """,
                            (task["task_id"], active_status)
                        )
                except Exception as db_error:
                    print(
                        f"[QUEUE] Failed to update status: "
                        f"{db_error}",
                        flush=True
                    )
            # clean uploaded data
            finally:
                if task["task_type"] == "training":
                    job_id = task["job_id"]
                    job_dir = BASE_DIR / "uploads" / job_id

                    if job_dir.exists():
                        shutil.rmtree(job_dir, ignore_errors=True)

                    print(
                        f"[QUEUE] Deleted uploads for {job_id}",
                        flush=True
                    )

        except Exception as error:
            print(
                f"[QUEUE] Database error: {error}",
                flush=True
            )
            stop_event.wait(POLL_INTERVAL)

    print("[QUEUE] manager stopped", flush=True)


def start_queue_manager(app):
    db_path = Path(app.config["DB_PATH"]).resolve()

    manager = threading.Thread(
        target=run_queue,
        args=(db_path,),
        daemon=True,
        name="StylioGPUQueue"
    )

    manager.start()

    return manager
