"""Tests for cv_app.database."""

import sqlite3
import pytest
from cv_app.database import init_schema, get_contacts, get_intros, get_experiences, get_other_infos
from cv_app.models import Contact, Intro, Experience, OtherInfo


class TestInitSchema:
    def test_creates_all_tables(self, temp_db):
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        conn.close()
        assert "contact" in tables
        assert "intro" in tables
        assert "experience" in tables
        assert "other_info" in tables

    def test_contact_has_category_column(self, temp_db):
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(contact)")
        columns = {row[1] for row in cur.fetchall()}
        conn.close()
        assert "category" in columns


class TestSchemaVersion:
    def test_schema_version_set_after_init(self, temp_db):
        import sqlite3
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        cur.execute("SELECT version FROM schema_version")
        row = cur.fetchone()
        conn.close()
        assert row is not None
        assert row[0] == 1

    def test_init_schema_idempotent(self, temp_db):
        """重复执行 init_schema() 不改变版本与表结构。"""
        init_schema()
        init_schema()
        conn = sqlite3.connect(temp_db)
        cur = conn.cursor()
        version = cur.execute("SELECT version FROM schema_version").fetchone()[0]
        columns = {row[1] for row in cur.execute("PRAGMA table_info(contact)").fetchall()}
        conn.close()
        assert version == 1
        assert "category" in columns


class TestGetContacts:
    def test_returns_contact_objects(self, temp_db):
        contacts = get_contacts()
        assert all(isinstance(c, Contact) for c in contacts)

    def test_returns_all_records(self, temp_db):
        contacts = get_contacts()
        assert len(contacts) == 3

    def test_category_field_present(self, temp_db):
        contacts = get_contacts()
        categories = {c.category for c in contacts}
        assert "main" in categories
        assert "link" in categories

    def test_sorted_by_sort_order(self, temp_db):
        contacts = get_contacts()
        orders = [c.sort_order for c in contacts]
        assert orders == sorted(orders)


class TestGetIntros:
    def test_returns_intro_objects(self, temp_db):
        intros = get_intros()
        assert all(isinstance(i, Intro) for i in intros)

    def test_has_basic_and_skills(self, temp_db):
        intros = get_intros()
        types = {i.section_type for i in intros}
        assert "basic" in types
        assert "skills" in types


class TestGetExperiences:
    def test_returns_experience_objects(self, temp_db):
        exps = get_experiences()
        assert all(isinstance(e, Experience) for e in exps)

    def test_sorted_by_sort_order(self, temp_db):
        exps = get_experiences()
        orders = [e.sort_order for e in exps]
        assert orders == sorted(orders)


class TestGetOtherInfos:
    def test_returns_otherinfo_objects(self, temp_db):
        others = get_other_infos()
        assert all(isinstance(o, OtherInfo) for o in others)

    def test_has_expected_data(self, temp_db):
        others = get_other_infos()
        titles = {o.title for o in others}
        assert "Open Source" in titles
