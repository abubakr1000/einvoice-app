import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "submissions.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_submitted TEXT,
            taxpayer TEXT,
            internal_id TEXT,
            receiver_trn TEXT,
            description TEXT,
            months REAL,
            unit_price REAL,
            total_amount REAL,
            status TEXT,
            eta_uuid TEXT,
            pdf_path TEXT,
            error_screenshot_path TEXT,
            error_message TEXT
        )
    """)
    conn.commit()

    # ── Migrate existing DB: add taxpayer column if it doesn't exist yet ──
    existing = {row[1] for row in conn.execute("PRAGMA table_info(submissions)")}
    if "taxpayer" not in existing:
        conn.execute("ALTER TABLE submissions ADD COLUMN taxpayer TEXT DEFAULT ''")
        conn.commit()

    conn.close()


def save_submission(data: dict):
    conn = get_connection()
    conn.execute("""
        INSERT INTO submissions (
            date_submitted, taxpayer, internal_id, receiver_trn, description,
            months, unit_price, total_amount, status,
            eta_uuid, pdf_path, error_screenshot_path, error_message
        ) VALUES (
            :date_submitted, :taxpayer, :internal_id, :receiver_trn, :description,
            :months, :unit_price, :total_amount, :status,
            :eta_uuid, :pdf_path, :error_screenshot_path, :error_message
        )
    """, data)
    conn.commit()
    conn.close()


def get_submissions_for_taxpayer(taxpayer_key: str) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM submissions WHERE taxpayer = ? ORDER BY date_submitted DESC",
        (taxpayer_key,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_submissions() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM submissions ORDER BY date_submitted DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_submissions_for_taxpayer(taxpayer_key: str):
    conn = get_connection()
    conn.execute("DELETE FROM submissions WHERE taxpayer = ?", (taxpayer_key,))
    conn.commit()
    conn.close()


def clear_all_submissions():
    conn = get_connection()
    conn.execute("DELETE FROM submissions")
    conn.commit()
    conn.close()
