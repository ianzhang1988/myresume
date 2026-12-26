"""Tests for cv_app.pdf_exporter."""

import os
import re
import sqlite3
import pytest
import pymupdf as fitz
import cv_app.pdf_exporter as pdf_exporter
from cv_app.pdf_exporter import _prepare_html, _strip_duplicate_heading, export_pdf


def _find_hidden_divs(html: str) -> list[str]:
    """提取 style 同时含 color: 与 font-size: 声明的 div 内容（隐形文字载体特征）。

    隐形文字功能已于 2026-12 下线（DECISIONS.md D11），此 helper 用于
    「无隐形文字」回归断言：只按结构特征识别，不锁具体颜色/字号值。
    """
    hidden = []
    for style, content in re.findall(r'<div style="([^"]*)"[^>]*>(.*?)</div>', html, re.DOTALL):
        if "color:" in style and "font-size:" in style:
            hidden.append(content)
    return hidden


class TestStripDuplicateHeading:
    @pytest.mark.parametrize("prefix", ["#", "##", "###"])
    def test_removes_matching_heading(self, prefix):
        md = f"{prefix} TestCorp\n\nSome content"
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

    def test_keeps_h4_heading(self):
        """四级标题不去除：text_utils 只处理 #/##/###，以实际行为固定。"""
        md = "#### TestCorp\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == md

    def test_keeps_heading_without_space(self):
        """"#Title"（# 后无空格）不匹配 "# " 前缀，不去除。"""
        md = "#TestCorp\n\nSome content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == md

    def test_keeps_matching_heading_on_later_line(self):
        """匹配标题不在首行时不去除（只检查首行）。"""
        md = "Some intro\n# TestCorp\n\nMore content"
        result = _strip_duplicate_heading(md, "TestCorp")
        assert result == md


class TestPrepareHtml:
    def test_prepare_html_renders_resume_data(self, temp_db):
        """一次渲染覆盖主要数据：姓名/公司/other 标题/summary markdown。"""
        html = _prepare_html()
        assert "Test User" in html
        assert "TestCorp" in html
        assert "Open Source" in html
        # summary 中 "**Backend**" 应渲染为 <strong>
        assert "<strong>Backend</strong>" in html

    def test_full_detail_toggle(self, temp_db):
        """full_detail 正反对照：True 含 detail 内容，False 不含。"""
        html_full = _prepare_html(full_detail=True)
        assert "Performance tuning" in html_full
        html_brief = _prepare_html(full_detail=False)
        assert "Performance tuning" not in html_brief

    def test_no_hidden_text_in_html(self, temp_db):
        """隐形文字功能已下线（D11）：HTML 不得再出现隐藏载体 div。"""
        for full_detail in (True, False):
            html = _prepare_html(full_detail=full_detail)
            assert not _find_hidden_divs(html), "不应存在 style 同时含 color:/font-size: 的隐藏 div"

    def test_no_parsing_barriers(self, temp_db):
        """PDF HTML 不含 AI 解析障碍（无图片、无绝对定位）。"""
        pdf_html = _prepare_html(full_detail=True)
        assert "<img" not in pdf_html.lower(), "PDF 含图片，AI 无法解析"
        assert "position:absolute" not in pdf_html.lower(), "PDF 含绝对定位，AI 难以解析"

    def test_prepare_html_with_variant_id(self, temp_db):
        """--pdf --variant 的数据源：变体 HTML 含变体改动、不含 master 原文；master 不受污染。

        拦住：导出错数据源（投出去的简历是 master 而非定制版）。
        """
        from cv_app.variants import apply_changes, create_variant

        vid = create_variant("v-pdf")
        conn = sqlite3.connect(temp_db)
        origin, old_summary = conn.execute(
            "SELECT id, summary FROM experience WHERE variant_id IS NULL ORDER BY id LIMIT 1"
        ).fetchone()
        conn.close()
        apply_changes(vid, {"updates": [
            {"table": "experience", "origin_row_id": origin,
             "field": "summary", "value": "PDF_VARIANT_MARKER 改写"},
        ]})

        variant_html = _prepare_html(variant_id=vid)
        assert "PDF_VARIANT_MARKER" in variant_html
        assert old_summary not in variant_html
        assert "PDF_VARIANT_MARKER" not in _prepare_html()

    def test_summary_skills_single_column_sections(self, temp_db):
        """解析层 P1+P3 契约：Summary/Skills 独立标准标题单栏区块，无双栏 table。

        拦住：ATS/解析器定位不到技能区（技能清单是机器抽取权重最高的区块）。
        """
        html = _prepare_html()
        assert "<h2>Summary</h2>" in html
        assert "<h2>Skills</h2>" in html
        assert "intro-table" not in html
        assert "<h2>Introduction</h2>" not in html
        # 技能内容出现在 Skills 标题之后（标题定位契约）
        skills_pos = html.index("<h2>Skills</h2>")
        assert html.index("Kubernetes") > skills_pos

    def test_prepare_html_strips_duplicate_heading(self, temp_db):
        """渲染层接线：_prepare_html 应真的调用 strip（纯函数测试拦不住"忘了调用"）。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2023.01 - 至今", "DupCorp", "dev", "# DupCorp\n- did stuff", 9),
        )
        conn.commit()
        conn.close()
        html = _prepare_html(full_detail=True)
        assert "<h1>DupCorp</h1>" not in html
        assert "did stuff" in html

    def test_link_contact_in_website_section(self, temp_db):
        """category='link' 的联系人应进 website 区而非 contact-bar。"""
        conn = sqlite3.connect(temp_db)
        link_value = conn.execute(
            "SELECT value FROM contact WHERE category = 'link'"
        ).fetchone()[0]
        conn.close()
        html = _prepare_html()
        m = re.search(r'<div class="website-bar">(.*?)</div>', html, re.DOTALL)
        assert m, "存在 link 类联系人时应渲染 website-bar"
        assert link_value in m.group(1)
        contact_bar = re.search(r'<div class="contact-bar">(.*?)</div>', html, re.DOTALL)
        assert contact_bar and link_value not in contact_bar.group(1)

    def test_contact_bar_absent_without_main_contacts(self, temp_db):
        """删除全部 main 联系人后整个 contact-bar 不渲染（{% if main_contacts %} 分支）。"""
        conn = sqlite3.connect(temp_db)
        conn.execute("DELETE FROM contact WHERE category = 'main'")
        conn.commit()
        conn.close()
        html = _prepare_html()
        assert 'class="contact-bar"' not in html
        # link 联系人不受影响，website-bar 仍在
        assert 'class="website-bar"' in html

    def test_empty_db_returns_valid_html_without_sections(self, temp_db):
        """4 表全空：返回合法 HTML，且三大区块标题均不渲染。"""
        conn = sqlite3.connect(temp_db)
        for table in ("contact", "intro", "experience", "other_info"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
        conn.close()
        html = _prepare_html()
        assert html.lstrip().lower().startswith("<!doctype html>")
        assert "</html>" in html
        assert "<h2>Summary</h2>" not in html
        assert "<h2>Skills</h2>" not in html
        assert "<h2>Work Experience</h2>" not in html
        assert "<h2>Other Information</h2>" not in html

    def test_company_name_is_html_escaped(self, temp_db):
        """含 HTML 特殊字符的公司名应被转义（模板 autoescape）。"""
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


class TestExportPdf:
    def test_export_pdf_contains_resume_data(self, temp_db, tmp_path):
        pdf_path = tmp_path / "resume.pdf"
        export_pdf(str(pdf_path), full_detail=True)
        doc = fitz.open(str(pdf_path))
        text = "".join(page.get_text() for page in doc)
        doc.close()
        assert "Test User" in text, "PDF should contain name from seed data"
        assert "TestCorp" in text, "PDF should contain company from seed data"
        assert "Senior Backend Engineer" in text, "PDF should contain position from seed data"
        assert "Open Source" in text, "PDF should contain other info title from seed data"

    def test_export_pdf_no_hidden_text_in_text_layer(self, temp_db, tmp_path):
        """真实 PDF 文本层验证：隐形文字已下线（D11），不得再有极小字号 span。

        < 2pt 的 span 是隐形文字载体的结构特征（人类不可读），只锁属性不锁措辞。
        """
        pdf_path = tmp_path / "resume.pdf"
        export_pdf(str(pdf_path), full_detail=True)
        doc = fitz.open(str(pdf_path))
        tiny_spans = [
            span["text"]
            for page in doc
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["size"] < 2
        ]
        doc.close()
        assert not tiny_spans, "不应存在 < 2pt 的极小字号 span（隐形文字载体）"

    def test_export_pdf_failure_leaves_no_partial_file(self, temp_db, tmp_path, monkeypatch):
        """原子写契约（S1）：导出中途异常时，不残留残缺文件、不覆盖已有好文件。

        拦住：写一半的坏 PDF 被当成品投出去，或把上一份好简历覆盖成坏文件。
        """
        pdf_path = tmp_path / "resume.pdf"
        original = b"OLD GOOD PDF"
        pdf_path.write_bytes(original)

        def boom(self, writer, rectfn, positioner=None):
            raise RuntimeError("模拟写入中途崩溃")

        monkeypatch.setattr(pdf_exporter.fitz.Story, "write", boom)
        with pytest.raises(RuntimeError, match="模拟写入中途崩溃"):
            export_pdf(str(pdf_path))

        # 旧文件原封不动，且目录下无临时文件残留
        assert pdf_path.read_bytes() == original
        assert os.listdir(tmp_path) == ["resume.pdf"]


class TestRenderPdfBytes:
    """render_pdf_bytes：内存流导出，与 export_pdf 共用 _build_story。"""

    def test_brief_and_full_bytes(self, temp_db):
        from cv_app.pdf_exporter import render_pdf_bytes

        brief = render_pdf_bytes(full_detail=False)
        full = render_pdf_bytes(full_detail=True)
        assert brief.startswith(b"%PDF") and full.startswith(b"%PDF")

        def _text(data: bytes) -> str:
            with fitz.open(stream=data, filetype="pdf") as doc:
                return "".join(page.get_text() for page in doc)

        brief_text = _text(brief)
        assert "TestCorp" in brief_text
        assert "Performance tuning" not in brief_text
        assert "Performance tuning" in _text(full)

    def test_multipage_detail_not_truncated_at_page_break(self, temp_db):
        """回归：详情块跨页时不得提前结束（曾因 .item-detail padding 导致后续经历整段丢失）。"""
        conn = sqlite3.connect(temp_db)
        long_detail = "## 职责\n" + "\n".join(
            f"- 第 {i} 条：负责分布式系统性能优化与稳定性建设，覆盖监控告警、限流降级与故障演练"
            for i in range(35)
        )
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2015.01 - 2018.01", "PageBreakCorp", "长详情跨页测试", long_detail, 0),
        )
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2012.01 - 2014.12", "TailCorp", "尾段公司", "## 尾段详情标记", 99),
        )
        conn.commit()
        conn.close()

        data = pdf_exporter.render_pdf_bytes(full_detail=True)
        with fitz.open(stream=data, filetype="pdf") as doc:
            assert len(doc) >= 2, "长详情应产生多页"
            text = "".join(page.get_text() for page in doc)
        assert "TailCorp" in text, "跨页后尾段经历被截断"
        assert "尾段详情标记" in text
