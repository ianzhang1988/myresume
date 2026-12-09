"""Tests for cv_app.web_editor."""

import sqlite3
import pytest
from cv_app.web_editor import app


def _get_contact_id(temp_db, type_val: str) -> int:
    """Query the temp database for a contact id by type."""
    conn = sqlite3.connect(temp_db)
    cur = conn.cursor()
    cur.execute("SELECT id FROM contact WHERE type = ?", (type_val,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else -1


@pytest.fixture
def client(temp_db):
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


class TestIndexRoute:
    def test_returns_200(self, client):
        resp = client.get("/")
        assert resp.status_code == 200

    def test_contains_table_names(self, client):
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "contact" in html
        assert "intro" in html
        assert "experience" in html
        assert "other_info" in html

    def test_contains_seed_data(self, client):
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "Test User" in html or "test@example.com" in html


class TestAddRoute:
    def test_add_contact_returns_200(self, client):
        resp = client.get("/add/contact")
        assert resp.status_code == 200

    def test_add_experience_returns_200(self, client):
        resp = client.get("/add/experience")
        assert resp.status_code == 200

    def test_unknown_table_redirects(self, client):
        resp = client.get("/add/unknown")
        assert resp.status_code == 302  # redirect

    def test_add_contact_renders_category_select(self, client):
        """枚举字段 category 应渲染为下拉框。"""
        resp = client.get("/add/contact")
        html = resp.data.decode("utf-8")
        assert "<select" in html
        assert '<option value="main">main</option>' in html
        assert '<option value="link">link</option>' in html

    def test_add_intro_renders_section_type_select(self, client):
        """枚举字段 section_type 应渲染为下拉框。"""
        resp = client.get("/add/intro")
        html = resp.data.decode("utf-8")
        assert "<select" in html
        assert '<option value="basic">basic</option>' in html
        assert '<option value="skills">skills</option>' in html


class TestSaveRoute:
    def test_create_new_record(self, client):
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "1234567890", "sort_order": "3", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        # Verify record exists in listing
        assert b"1234567890" in resp.data or "1234567890" in resp.data.decode("utf-8")

    def test_update_existing_record(self, client, temp_db):
        email_id = _get_contact_id(temp_db, "Email")
        resp = client.post(
            f"/save/contact/{email_id}",
            data={"type": "Email", "value": "updated@example.com", "sort_order": "1", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert "updated@example.com" in resp.data.decode("utf-8")

    def test_unknown_table_redirects(self, client):
        resp = client.post("/save/unknown/0", data={"x": "y"})
        assert resp.status_code == 302

    def test_empty_sort_order_saved_as_integer_zero(self, client, temp_db):
        """清空的 number 输入框应以整数 0 入库，而不是空串。"""
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "000", "sort_order": "", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT sort_order, typeof(sort_order) FROM contact WHERE value = '000'"
        ).fetchone()
        conn.close()
        assert row is not None
        assert row[0] == 0
        assert row[1] == "integer"

    def test_non_integer_sort_order_rejected(self, client, temp_db):
        """非整数 sort_order 应拒绝保存并提示错误。"""
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "111", "sort_order": "abc", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert "必须是整数" in resp.data.decode("utf-8")
        conn = sqlite3.connect(temp_db)
        row = conn.execute("SELECT id FROM contact WHERE value = '111'").fetchone()
        conn.close()
        assert row is None


class TestDeleteRoute:
    def test_delete_record(self, client, temp_db):
        github_id = _get_contact_id(temp_db, "GitHub")
        resp = client.post(
            f"/delete/contact/{github_id}",
            follow_redirects=True,
        )
        assert resp.status_code == 200
        # Should no longer show the deleted record
        assert "github.com/testuser" not in resp.data.decode("utf-8")

    def test_unknown_table_redirects(self, client):
        resp = client.post("/delete/unknown/1")
        assert resp.status_code == 302


class TestEditRoute:
    def test_edit_existing_returns_200(self, client, temp_db):
        name_id = _get_contact_id(temp_db, "Name")
        resp = client.get(f"/edit/contact/{name_id}")
        assert resp.status_code == 200
        # Form should pre-fill with existing data
        assert "Test User" in resp.data.decode("utf-8")

    def test_edit_nonexistent_redirects(self, client):
        resp = client.get("/edit/contact/999")
        assert resp.status_code == 302

    def test_unknown_table_redirects(self, client):
        resp = client.get("/edit/unknown/1")
        assert resp.status_code == 302


class TestConsistency:
    """Tests verifying behavior remains consistent after code changes."""

    def test_database_error_shows_flash(self, client, temp_db):
        """Verify sqlite3.Error is caught and flash message is shown (P4 fix)."""
        import sqlite3
        # Add a UNIQUE constraint on contact.value to trigger IntegrityError
        conn = sqlite3.connect(temp_db)
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_contact_value ON contact(value)")
        conn.commit()
        conn.close()
        # First insert succeeds
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "123", "sort_order": "99", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert "新增成功" in resp.data.decode("utf-8")
        # Second insert with same value triggers IntegrityError
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone2", "value": "123", "sort_order": "100", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "保存失败" in html

    def test_sanitize_html_present(self, client):
        """Verify sanitizeHtml function exists in edit page (P4 fix)."""
        resp = client.get("/add/contact")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "function sanitizeHtml(" in html
