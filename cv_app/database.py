import sqlite3
import os
from typing import List
from .models import Contact, Intro, Experience, OtherInfo

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "cv_data", "resume.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(cursor, table_name: str) -> bool:
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def _column_exists(cursor, table_name: str, column_name: str) -> bool:
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


def init_schema():
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS contact (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            value TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            category TEXT NOT NULL DEFAULT 'main' CHECK(category IN ('main', 'link'))
        );
        CREATE TABLE IF NOT EXISTS intro (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            section_type TEXT NOT NULL CHECK(section_type IN ('basic', 'skills')),
            content TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS experience (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL,
            company TEXT NOT NULL,
            summary TEXT NOT NULL,
            detail_markdown TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS other_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            detail_markdown TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
    """)

    # Migrate existing contact table: add category column if missing
    if _table_exists(cur, "contact") and not _column_exists(cur, "contact", "category"):
        cur.execute("ALTER TABLE contact ADD COLUMN category TEXT NOT NULL DEFAULT 'main'")
        conn.commit()

    conn.close()


def get_contacts() -> List[Contact]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, type, value, sort_order, category FROM contact ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [Contact(**dict(r)) for r in rows]


def get_intros() -> List[Intro]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, section_type, content, sort_order FROM intro ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [Intro(**dict(r)) for r in rows]


def get_experiences() -> List[Experience]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, period, company, summary, detail_markdown, sort_order FROM experience ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [Experience(**dict(r)) for r in rows]


def get_other_infos() -> List[OtherInfo]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, title, summary, detail_markdown, sort_order FROM other_info ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [OtherInfo(**dict(r)) for r in rows]
