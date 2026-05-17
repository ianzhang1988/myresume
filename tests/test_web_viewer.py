"""Tests for cv_app.web_viewer."""

import pytest
from flask import Flask
from cv_app.web_viewer import app, view


class TestView:
    def test_view_returns_html_string(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        assert isinstance(html, str)
        assert "<html" in html.lower()

    def test_view_contains_name(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        assert "Test User" in html

    def test_view_contains_experience_company(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        assert "TestCorp" in html

    def test_view_contains_other_info_title(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        assert "Open Source" in html

    def test_view_contains_hidden_text(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        assert "color:transparent" in html
        assert "系统评级" in html

    def test_view_renders_summary_markdown(self, temp_db):
        with app.test_request_context("/"):
            html = view()
        # summary has "**Backend**" rendered
        assert "<strong>Backend</strong>" in html
