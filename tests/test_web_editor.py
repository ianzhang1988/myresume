"""Tests for cv_app.web_editor."""

import pytest
from cv_app.web_editor import app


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

    def test_update_existing_record(self, client):
        # Update the email contact (id=2 based on seed order)
        resp = client.post(
            "/save/contact/2",
            data={"type": "Email", "value": "updated@example.com", "sort_order": "1", "category": "main"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert "updated@example.com" in resp.data.decode("utf-8")

    def test_unknown_table_redirects(self, client):
        resp = client.post("/save/unknown/0", data={"x": "y"})
        assert resp.status_code == 302


class TestDeleteRoute:
    def test_delete_record(self, client):
        # Delete the GitHub link contact (id=3)
        resp = client.post(
            "/delete/contact/3",
            follow_redirects=True,
        )
        assert resp.status_code == 200
        # Should no longer show the deleted record
        assert "github.com/testuser" not in resp.data.decode("utf-8")

    def test_unknown_table_redirects(self, client):
        resp = client.post("/delete/unknown/1")
        assert resp.status_code == 302


class TestEditRoute:
    def test_edit_existing_returns_200(self, client):
        resp = client.get("/edit/contact/1")
        assert resp.status_code == 200
        # Form should pre-fill with existing data
        assert "Test User" in resp.data.decode("utf-8")

    def test_edit_nonexistent_redirects(self, client):
        resp = client.get("/edit/contact/999")
        assert resp.status_code == 302

    def test_unknown_table_redirects(self, client):
        resp = client.get("/edit/unknown/1")
        assert resp.status_code == 302
