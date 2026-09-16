"""SQLite database setup for Acadex."""
import os
import sqlite3
from pathlib import Path

# Local: project data/. Vercel/Lambda: only /tmp is writable.
if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    DB_PATH = Path("/tmp") / "acadex.db"
else:
    DB_PATH = Path(__file__).parent / "data" / "acadex.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    c = conn.cursor()

    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            grade TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            subject TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            class_id INTEGER NOT NULL REFERENCES classes(id),
            name TEXT NOT NULL,
            parent_user_id INTEGER REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            subject TEXT
        );

        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            score REAL NOT NULL,
            previous_score REAL,
            recorded_at TEXT NOT NULL,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            exam_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exam_results (
            id INTEGER PRIMARY KEY,
            exam_id INTEGER NOT NULL REFERENCES exams(id),
            student_id INTEGER NOT NULL REFERENCES students(id),
            score REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS concepts (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            concept_name TEXT NOT NULL,
            score REAL NOT NULL,
            exam_id INTEGER REFERENCES exams(id),
            difficulty_count INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS interventions (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            teacher_id INTEGER NOT NULL REFERENCES teachers(id),
            intervention TEXT NOT NULL,
            notes TEXT,
            before_score REAL,
            after_score REAL,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS school_events (
            id INTEGER PRIMARY KEY,
            event_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            class_id INTEGER REFERENCES classes(id),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            missed_days INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active'
        );

        CREATE TABLE IF NOT EXISTS missed_lessons (
            id INTEGER PRIMARY KEY,
            event_id INTEGER NOT NULL REFERENCES school_events(id),
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            lesson_title TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recovery_plans (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            event_id INTEGER REFERENCES school_events(id),
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active',
            available_days INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recovery_tasks (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES recovery_plans(id),
            day_number INTEGER NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            task_type TEXT NOT NULL,
            content TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            progress INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS learning_materials (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            material_type TEXT NOT NULL,
            content TEXT NOT NULL,
            class_id INTEGER REFERENCES classes(id),
            student_id INTEGER REFERENCES students(id)
        );

        CREATE TABLE IF NOT EXISTS homework (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            due_date TEXT NOT NULL,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            from_user_id INTEGER NOT NULL REFERENCES users(id),
            to_user_id INTEGER NOT NULL REFERENCES users(id),
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            day TEXT NOT NULL,
            period INTEGER NOT NULL,
            subject TEXT NOT NULL,
            teacher_name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS student_notes (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS student_todos (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            is_done INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS study_plans (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            day TEXT NOT NULL,
            subject TEXT NOT NULL,
            task TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS offline_sync (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            task_id INTEGER,
            payload TEXT NOT NULL,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS school_alerts (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'info',
            created_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()
