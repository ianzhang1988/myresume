"""Tests for cv_app.web_viewer."""

import sqlite3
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

    def test_view_strips_duplicate_heading(self, temp_db):
        """detail 首行与公司名重复的 heading 应被剥离，不再渲染两遍标题。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2023.01 - 至今", "DupCorp", "dev", "# DupCorp\n- did stuff", 9),
        )
        conn.commit()
        conn.close()
        with app.test_request_context("/"):
            html = view()
        assert "<h1>DupCorp</h1>" not in html
        assert "did stuff" in html

    def test_view_hides_phone_contacts(self, temp_db):
        """Phone 类型联系人与 TUI 端对齐，Web 端不展示（防爬虫/隐私）。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
            ("Phone", "+86 138-0000-0000", 3, "main"),
        )
        conn.commit()
        conn.close()
        with app.test_request_context("/"):
            html = view()
        assert "+86 138-0000-0000" not in html
