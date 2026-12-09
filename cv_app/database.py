import sqlite3
import os
from contextlib import contextmanager
from typing import List, Generator
from .models import Contact, Intro, Experience, OtherInfo

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "cv_data", "resume.db")


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _table_exists(cursor, table_name: str) -> bool:
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def _column_exists(cursor, table_name: str, column_name: str) -> bool:
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


def _get_schema_version(cursor) -> int:
    cursor.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)")
    # 取 MAX 兼容历史遗留的多行数据；空表时 MAX 返回 NULL
    row = cursor.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return row[0] if row and row[0] is not None else 0


def _set_schema_version(cursor, version: int) -> None:
    # version 是主键，INSERT OR REPLACE 会堆积多行；先清空再插入保证恒为单行
    cursor.execute("DELETE FROM schema_version")
    cursor.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))


def _migrate_1_add_contact_category(cursor) -> None:
    """Migration 1: add category column to contact table."""
    if _table_exists(cursor, "contact") and not _column_exists(cursor, "contact", "category"):
        cursor.execute("ALTER TABLE contact ADD COLUMN category TEXT NOT NULL DEFAULT 'main'")


_VARIANT_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS variant (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        company TEXT,
        role TEXT,
        jd_text TEXT,
        note TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
"""

# 参与变体快照的表（contact 无按 JD 定制场景，不加变体列）
VARIANT_TABLES = ("intro", "experience", "other_info")


def _migrate_2_add_variants(cursor) -> None:
    """Migration 2: add variant table and variant_id/origin_row_id columns.

    variant_id: NULL = master 行，否则指向 variant.id
    origin_row_id: 变体行复制来源的 master 行 id；变体新增行为 NULL
    """
    cursor.executescript(_VARIANT_TABLE_SQL)
    for table in VARIANT_TABLES:
        if not _table_exists(cursor, table):
            continue
        if not _column_exists(cursor, table, "variant_id"):
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN variant_id INTEGER")
        if not _column_exists(cursor, table, "origin_row_id"):
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN origin_row_id INTEGER")


# 迁移注册表：版本号 -> 迁移函数。新增迁移只需编写函数并在此注册一行。
MIGRATIONS = {
    1: _migrate_1_add_contact_category,
    2: _migrate_2_add_variants,
}


def init_schema():
    # sqlite 不会自动创建缺失的父目录
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    with get_db() as conn:
        cur = conn.cursor()

        # 1. Create base tables（基础脚本保持最新结构；migration 负责旧库升级）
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
                sort_order INTEGER NOT NULL DEFAULT 0,
                variant_id INTEGER,
                origin_row_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS experience (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period TEXT NOT NULL,
                company TEXT NOT NULL,
                summary TEXT NOT NULL,
                detail_markdown TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                variant_id INTEGER,
                origin_row_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS other_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                detail_markdown TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                variant_id INTEGER,
                origin_row_id INTEGER
            );
        """)
        cur.executescript(_VARIANT_TABLE_SQL)

        # 2. Run pending migrations in version order
        current_version = _get_schema_version(cur)
        for version in sorted(MIGRATIONS):
            if version > current_version:
                MIGRATIONS[version](cur)
                current_version = version

        _set_schema_version(cur, current_version)
        conn.commit()


def get_contacts() -> List[Contact]:
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, type, value, sort_order, category FROM contact ORDER BY sort_order, id")
        rows = cur.fetchall()
        return [Contact(**dict(r)) for r in rows]


def _variant_filter(variant_id, params: list):
    """生成变体过滤 SQL 片段：None = 只看 master 行，否则只看该变体的行。"""
    if variant_id is None:
        return "variant_id IS NULL"
    params.append(variant_id)
    return "variant_id = ?"


def get_intros(variant_id=None) -> List[Intro]:
    params: list = []
    where = _variant_filter(variant_id, params)
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, section_type, content, sort_order FROM intro WHERE {where} ORDER BY sort_order, id",
            params,
        )
        rows = cur.fetchall()
        return [Intro(**dict(r)) for r in rows]


def get_experiences(variant_id=None) -> List[Experience]:
    params: list = []
    where = _variant_filter(variant_id, params)
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, period, company, summary, detail_markdown, sort_order FROM experience WHERE {where} ORDER BY sort_order, id",
            params,
        )
        rows = cur.fetchall()
        return [Experience(**dict(r)) for r in rows]


def get_other_infos(variant_id=None) -> List[OtherInfo]:
    params: list = []
    where = _variant_filter(variant_id, params)
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, title, summary, detail_markdown, sort_order FROM other_info WHERE {where} ORDER BY sort_order, id",
            params,
        )
        rows = cur.fetchall()
        return [OtherInfo(**dict(r)) for r in rows]
