"""Shared pytest fixtures."""

import os
import sqlite3
import tempfile
import pytest


def _shm_dir():
    """测试库落盘位置：优先 tmpfs（/dev/shm）。

    容器 overlayfs 上 SQLite 每次 commit 的 fsync 要 ~81ms（全套件 33-46s），
    tmpfs 上 ~1ms（全套件 ~5s）。不可写时回落 tempfile 默认目录。
    """
    shm = "/dev/shm"
    if os.path.isdir(shm) and os.access(shm, os.W_OK):
        return shm
    return None


_SHM_DIR = _shm_dir()


@pytest.fixture
def temp_db(monkeypatch):
    """Create a temporary SQLite DB with seed data and monkeypatch DB_PATH."""
    fd, path = tempfile.mkstemp(suffix=".db", dir=_SHM_DIR)
    os.close(fd)

    import cv_app.database as db_module

    monkeypatch.setattr(db_module, "DB_PATH", path)

    db_module.init_schema()

    conn = sqlite3.connect(path)
    cur = conn.cursor()

    # Seed contacts: name, main contact, link
    # NOTE: 故意以与 sort_order 相反的顺序插入，使排序测试具备判别力
    # （若插入顺序与 sort_order 一致，删掉 SQL 的 ORDER BY 测试照样绿）。
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("GitHub", "https://github.com/testuser", 2, "link"),
    )
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("Email", "test@example.com", 1, "main"),
    )
    cur.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("Name", "Test User", 0, "main"),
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
    # NOTE: 同样以与 sort_order 相反的顺序插入（见上方 contact 注释）。
    # position 留空一行（FirstJob），覆盖「空职位不显示分隔符」分支
    cur.execute(
        "INSERT INTO experience (period, company, position, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
        ("2018.01 - 2020.05", "FirstJob", "", "Junior dev", "", 2),
    )
    cur.execute(
        "INSERT INTO experience (period, company, position, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
        ("2020.06 - 2022.02", "OldInc", "Full-stack Engineer", "Full-stack dev", "OldInc\n- Frontend\n- Backend", 1),
    )
    cur.execute(
        "INSERT INTO experience (period, company, position, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
        ("2022.03 - 至今", "TestCorp", "Senior Backend Engineer", "**Backend** engineer", "## Responsibilities\n- API design\n- Performance tuning", 0),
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

    # WAL 模式可能留下 -wal/-shm 副文件，一并清理
    for suffix in ("", "-wal", "-shm"):
        try:
            os.unlink(path + suffix)
        except FileNotFoundError:
            pass
