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


def test_insert_sample_data_on_empty_db(temp_db):
    """Empty tables: insert_sample_data() succeeds without force."""
    _clear_all_tables(temp_db)

    main.insert_sample_data()

    assert len(get_contacts()) == len(main.SAMPLE_DATA["contact"])
    assert len(get_intros()) == len(main.SAMPLE_DATA["intro"])
    assert len(get_experiences()) == len(main.SAMPLE_DATA["experience"])
    assert len(get_other_infos()) == len(main.SAMPLE_DATA["other_info"])


def test_insert_sample_data_refuses_non_empty_without_force(temp_db):
    """Non-empty tables without force: raises RuntimeError, data untouched."""
    before = len(get_contacts())

    with pytest.raises(RuntimeError, match="--force"):
        main.insert_sample_data()

    assert len(get_contacts()) == before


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
