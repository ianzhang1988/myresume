"""Shared pytest fixtures."""

import os
import sqlite3
import tempfile
import pytest


@pytest.fixture
def temp_db(monkeypatch):
    """Create a temporary SQLite DB with seed data and monkeypatch DB_PATH."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    import cv_app.database as db_module
    import cv_app.web_editor as editor_module

    monkeypatch.setattr(db_module, "DB_PATH", path)
    monkeypatch.setattr(editor_module, "DB_PATH", path)

    db_module.init_schema()

    conn = sqlite3.connect(path)
    cur = conn.cursor()

    # Seed contacts: name, main contact, link
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("Name", "Test User", 0, "main"),
    )
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("Email", "test@example.com", 1, "main"),
    )
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("GitHub", "https://github.com/testuser", 2, "link"),
    )

    # Seed intros
    cur.execute(
        "INSERT INTO intro (section_type, content, sort_order) VALUES (?, ?, ?)",
        ("basic", "**Name:** Test User\n**Location:** Beijing", 0),
    )
    cur.execute(
        "INSERT INTO intro (section_type, content, sort_order) VALUES (?, ?, ?)",
        ("skills", "- Python\n- Go\n- Kubernetes", 1),
    )

    # Seed experience (including one with empty detail to test edge case)
    cur.execute(
        "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
        ("2022.03 - 至今", "TestCorp", "**Backend** engineer", "## Responsibilities\n- API design\n- Performance tuning", 0),
    )
    cur.execute(
        "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
        ("2020.06 - 2022.02", "OldInc", "Full-stack dev", "OldInc\n- Frontend\n- Backend", 1),
    )
    cur.execute(
        "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
        ("2018.01 - 2020.05", "FirstJob", "Junior dev", "", 2),
    )

    # Seed other_info (2 items to test sort_order)
    cur.execute(
        "INSERT INTO other_info (title, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?)",
        ("Open Source", "Contributor to **Flask**", "## Projects\n- flask-plugin", 0),
    )
    cur.execute(
        "INSERT INTO other_info (title, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?)",
        ("Certifications", "AWS **Solutions Architect**", "## Details\n- Passed 2023", 1),
    )

    conn.commit()
    conn.close()

    yield path

    os.unlink(path)
