"""Tests for main.insert_sample_data() (--init-db / --force behavior)."""

import sqlite3

import pytest

import main
from cv_app.database import get_contacts, get_experiences, get_intros, get_other_infos

TABLES = ["contact", "intro", "experience", "other_info"]


def _clear_all_tables(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    for table in TABLES:
        cur.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()


def _table_counts(db_path):
    conn = sqlite3.connect(db_path)
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    conn.close()
    return counts


def test_insert_sample_data_on_empty_db(temp_db):
    """Empty tables: insert_sample_data() succeeds without force."""
    _clear_all_tables(temp_db)

    main.insert_sample_data()

    assert len(get_contacts()) == len(main.SAMPLE_DATA["contact"])
    assert len(get_intros()) == len(main.SAMPLE_DATA["intro"])
    assert len(get_experiences()) == len(main.SAMPLE_DATA["experience"])
    assert len(get_other_infos()) == len(main.SAMPLE_DATA["other_info"])


def test_insert_sample_data_refuses_non_empty_without_force(temp_db):
    """Non-empty tables without force: raises RuntimeError, all tables untouched."""
    before = _table_counts(temp_db)

    with pytest.raises(RuntimeError, match="--force"):
        main.insert_sample_data()

    # 4 张表行数均不变（防「先删后查」回归）
    assert _table_counts(temp_db) == before


def test_insert_sample_data_on_fresh_db_without_sqlite_sequence(monkeypatch, tmp_path):
    """全新空库（sqlite_sequence 尚不存在）直接插入示例数据不抛错。

    注：AUTOINCREMENT 表在 CREATE TABLE 时即生成 sqlite_sequence 且不可 DROP，
    因此该分支只在「手工建表（无 AUTOINCREMENT）的旧库/外部库」上可达，
    此处按此方式构造前置条件。
    """
    import cv_app.database as db_module

    path = str(tmp_path / "fresh.db")
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE contact (id INTEGER PRIMARY KEY, type TEXT NOT NULL, value TEXT NOT NULL,
                              sort_order INTEGER NOT NULL DEFAULT 0, category TEXT NOT NULL DEFAULT 'main');
        CREATE TABLE intro (id INTEGER PRIMARY KEY, section_type TEXT NOT NULL,
                            content TEXT NOT NULL, sort_order INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE experience (id INTEGER PRIMARY KEY, period TEXT NOT NULL, company TEXT NOT NULL,
                                 position TEXT NOT NULL DEFAULT '',
                                 summary TEXT NOT NULL, detail_markdown TEXT NOT NULL,
                                 sort_order INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE other_info (id INTEGER PRIMARY KEY, title TEXT NOT NULL, summary TEXT NOT NULL,
                                 detail_markdown TEXT NOT NULL, sort_order INTEGER NOT NULL DEFAULT 0);
    """)
    seq = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
    ).fetchone()
    conn.close()
    assert seq is None  # 确认走「sqlite_sequence 不存在」分支

    monkeypatch.setattr(db_module, "DB_PATH", path)
    main.insert_sample_data()

    assert _table_counts(path) == {t: len(main.SAMPLE_DATA[t]) for t in TABLES}


def test_insert_sample_data_force_overwrites_and_resets_sequence(temp_db):
    """force=True: wipes tables, re-inserts, and resets AUTOINCREMENT counters."""
    main.insert_sample_data(force=True)

    assert len(get_contacts()) == len(main.SAMPLE_DATA["contact"])

    conn = sqlite3.connect(temp_db)
    cur = conn.cursor()
    # IDs restart from 1 after sequence reset
    min_id = cur.execute("SELECT MIN(id) FROM contact").fetchone()[0]
    assert min_id == 1
    # sqlite_sequence counters match the newly inserted row counts
    for table in TABLES:
        seq = cur.execute(
            "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
        ).fetchone()
        count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert seq is not None and seq[0] == count
    conn.close()
