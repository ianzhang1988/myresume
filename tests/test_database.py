"""Tests for cv_app.database."""

import os
import sqlite3
import pytest
import cv_app.database as db_module
from cv_app.database import init_schema, get_contacts, get_intros, get_experiences, get_other_infos
from cv_app.models import Contact, Intro, Experience, OtherInfo

LATEST_VERSION = max(db_module.MIGRATIONS)


class TestInitSchema:
    def test_init_schema_creates_tables_and_version(self, temp_db):
        """建表齐全、contact 含 category 列、schema_version 推进到最新版本。"""
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        tables = {row[0] for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        columns = {row[1] for row in cur.execute("PRAGMA table_info(contact)")}
        version = cur.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        conn.close()
        assert {"contact", "intro", "experience", "other_info"} <= tables
        assert "category" in columns
        assert version == LATEST_VERSION

    def test_legacy_db_upgrade_matches_new_schema(self, monkeypatch, tmp_path):
        """旧库（contact 无 category 列、无 schema_version 表）升级后与新库一致：
        category 列出现、旧行迁移为 'main'、版本推进到最新版本。"""
        path = str(tmp_path / "legacy.db")
        conn = sqlite3.connect(path)
        conn.execute(
            "CREATE TABLE contact ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "type TEXT NOT NULL, value TEXT NOT NULL, "
            "sort_order INTEGER NOT NULL DEFAULT 0)"
        )
        conn.execute(
            "INSERT INTO contact (type, value, sort_order) VALUES ('Email', 'old@example.com', 0)"
        )
        conn.commit()
        conn.close()
        monkeypatch.setattr(db_module, "DB_PATH", path)

        init_schema()

        conn = sqlite3.connect(path)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(contact)")}
        row = conn.execute("SELECT value, category FROM contact").fetchone()
        version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        conn.close()
        assert "category" in columns
        assert row == ("old@example.com", "main")
        assert version == LATEST_VERSION


class TestSchemaVersion:
    def test_schema_version_set_after_init(self, temp_db):
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        cur.execute("SELECT version FROM schema_version")
        row = cur.fetchone()
        conn.close()
        assert row is not None
        assert row[0] == LATEST_VERSION

    def test_init_schema_idempotent(self, temp_db):
        """重复执行 init_schema() 不改变版本与表结构。"""
        init_schema()
        init_schema()
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        version = cur.execute("SELECT version FROM schema_version").fetchone()[0]
        columns = {row[1] for row in cur.execute("PRAGMA table_info(contact)").fetchall()}
        conn.close()
        assert version == LATEST_VERSION
        assert "category" in columns

    def test_set_schema_version_keeps_single_row(self, temp_db):
        """连续设置版本后读取应返回最新版本，且表中恒为单行。"""
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        db_module._set_schema_version(cur, 1)
        db_module._set_schema_version(cur, 2)
        assert db_module._get_schema_version(cur) == 2
        count = cur.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0]
        conn.close()
        assert count == 1

    def test_migration_runs_only_once(self, temp_db, monkeypatch):
        """已执行的迁移不会因版本追踪错误而重跑。"""
        calls = {"count": 0}

        def fake_migration(cursor):
            calls["count"] += 1

        monkeypatch.setitem(db_module.MIGRATIONS, 999, fake_migration)
        db_module.init_schema()
        db_module.init_schema()
        assert calls["count"] == 1
        conn = sqlite3.connect(temp_db)
        version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        conn.close()
        assert version == 999


class TestCheckConstraints:
    def test_rejects_invalid_contact_category(self, temp_db):
        """非法 category 被 CHECK 约束拒绝。"""
        conn = sqlite3.connect(temp_db)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO contact (type, value, sort_order, category) VALUES ('X', 'y', 0, 'bogus')"
            )
        conn.close()

    def test_rejects_invalid_intro_section_type(self, temp_db):
        """非法 section_type 被 CHECK 约束拒绝。"""
        conn = sqlite3.connect(temp_db)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO intro (section_type, content, sort_order) VALUES ('bogus', 'c', 0)"
            )
        conn.close()


class TestEmptyDb:
    def test_init_schema_creates_missing_parent_dir(self, monkeypatch, tmp_path):
        """DB 父目录不存在时 init_schema 自动创建（sqlite 不会自建目录）。"""
        path = str(tmp_path / "nested" / "dir" / "x.db")
        monkeypatch.setattr(db_module, "DB_PATH", path)
        init_schema()
        assert os.path.exists(path)

    def test_getters_return_empty_lists(self, monkeypatch, tmp_path):
        """空库（init_schema 后未 seed）各 getter 返回空列表而非抛错。"""
        path = str(tmp_path / "empty.db")
        monkeypatch.setattr(db_module, "DB_PATH", path)
        init_schema()

        assert get_contacts() == []
        assert get_intros() == []
        assert get_experiences() == []
        assert get_other_infos() == []


class TestGetContacts:
    def test_returns_all_records(self, temp_db):
        contacts = get_contacts()
        assert len(contacts) == 3 and all(isinstance(c, Contact) for c in contacts)

    def test_category_field_present(self, temp_db):
        contacts = get_contacts()
        categories = {c.category for c in contacts}
        assert "main" in categories
        assert "link" in categories

    def test_sorted_by_sort_order(self, temp_db):
        """seed 故意乱序插入，此处锁定精确排序结果。"""
        contacts = get_contacts()
        assert [c.sort_order for c in contacts] == [0, 1, 2]
        assert [c.type for c in contacts] == ["Name", "Email", "GitHub"]


class TestGetIntros:
    def test_has_basic_and_skills(self, temp_db):
        intros = get_intros()
        assert intros and all(isinstance(i, Intro) for i in intros)
        assert {i.section_type for i in intros} == {"basic", "skills"}


class TestGetExperiences:
    def test_sorted_by_sort_order(self, temp_db):
        """seed 故意乱序插入，此处锁定精确排序结果。"""
        exps = get_experiences()
        assert exps and all(isinstance(e, Experience) for e in exps)
        assert [e.sort_order for e in exps] == [0, 1, 2]
        assert [e.company for e in exps] == ["TestCorp", "OldInc", "FirstJob"]


class TestGetOtherInfos:
    def test_has_expected_data(self, temp_db):
        others = get_other_infos()
        assert others and all(isinstance(o, OtherInfo) for o in others)
        assert "Open Source" in {o.title for o in others}
