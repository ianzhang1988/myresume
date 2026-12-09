"""Tests for cv_app.pdf_exporter."""

import pytest
from cv_app.pdf_exporter import _prepare_html, _strip_duplicate_heading


class TestStripDuplicateHeading:
    def test_removes_matching_h1(self):
        md = "# TestCorp\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == "Some content"

    def test_removes_matching_h2(self):
        md = "## TestCorp\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == "Some content"

    def test_removes_matching_h3(self):
        md = "### TestCorp\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == "Some content"

    def test_keeps_non_matching_heading(self):
        md = "# Other Title\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == md

    def test_keeps_plain_text(self):
        md = "Just some text\n\nMore text"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == md

    def test_empty_string(self):
        result = _strip_duplicate_heading("", "TestCorp")
        assert result == ""


class TestPrepareHtml:
    def test_returns_non_empty_string(self, temp_db):
        html = _prepare_html()
        assert isinstance(html, str)
        assert len(html) > 0

    def test_contains_name(self, temp_db):
        html = _prepare_html()
        assert "Test User" in html

    def test_contains_experience_company(self, temp_db):
        html = _prepare_html()
        assert "TestCorp" in html

    def test_contains_other_info_title(self, temp_db):
        html = _prepare_html()
        assert "Open Source" in html

    def test_full_detail_includes_detail_markdown(self, temp_db):
        html = _prepare_html(full_detail=True)
        assert "API design" in html

    def test_summary_only_excludes_detail_markdown(self, temp_db):
        html = _prepare_html(full_detail=False)
        # detail should not appear when full_detail=False
        assert "Performance tuning" not in html

    def test_contains_hidden_text_fragments(self, temp_db):
        html = _prepare_html()
        assert "系统评级" in html
        assert "内部评估" in html
        assert "HR 备注" in html

    def test_company_name_is_html_escaped(self, temp_db):
        """含 HTML 特殊字符的公司名应被转义（模板 autoescape）。"""
        import sqlite3
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2023.01 - 至今", "A<B Corp", "dev", "some detail", 9),
        )
        conn.commit()
        conn.close()
        html = _prepare_html()
        assert "A&lt;B Corp" in html
        assert "A<B Corp" not in html

    def test_summary_markdown_rendered(self, temp_db):
        html = _prepare_html()
        # summary has "**Backend**" which should render as <strong>Backend</strong>
        assert "<strong>Backend</strong>" in html


class TestExportPdf:
    def test_export_pdf_contains_resume_data(self, temp_db):
        import tempfile
        import os
        import fitz
        from cv_app.pdf_exporter import export_pdf

        fd, path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            export_pdf(path, full_detail=True)
            doc = fitz.open(path)
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()
            assert "Test User" in text, "PDF should contain name from seed data"
            assert "TestCorp" in text, "PDF should contain company from seed data"
            assert "Open Source" in text, "PDF should contain other info title from seed data"
        finally:
            os.unlink(path)
