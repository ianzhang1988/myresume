"""Tests for cv_app.web_viewer."""

import re
import sqlite3
import pytest
from cv_app.web_viewer import app


@pytest.fixture
def client(temp_db):
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def _query_values(db_path: str, sql: str, params: tuple = ()) -> list:
    """查询 temp_db 返回单列值列表（避免硬编码 seed ID/顺序）。"""
    conn = sqlite3.connect(db_path)
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [r[0] for r in rows]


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


class TestVariantView:
    """变体直达端点：/variant/<id> 渲染变体快照 + 横幅；/ 永远是 master。"""

    def _make_variant_with_marker(self, temp_db):
        from cv_app.variants import apply_changes, create_variant

        vid = create_variant("acme-be", company="Acme", role="后端")
        origin = _query_values(
            temp_db,
            "SELECT id FROM experience WHERE variant_id IS NULL ORDER BY id LIMIT 1",
        )[0]
        apply_changes(vid, {"updates": [
            {"table": "experience", "origin_row_id": origin,
             "field": "summary", "value": "VARIANT_MARKER 内容"},
        ]})
        return vid, origin

    def test_variant_endpoint_shows_variant_content_with_banner(self, client, temp_db):
        """拦住：变体端点渲染错数据源（拿成 master）或漏横幅（用户看错版本）。"""
        vid, origin = self._make_variant_with_marker(temp_db)
        master_summary = _query_values(
            temp_db, "SELECT summary FROM experience WHERE id = ?", (origin,)
        )[0]

        resp = client.get(f"/variant/{vid}")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "VARIANT_MARKER" in html
        assert master_summary not in html
        assert "变体：acme-be" in html

    def test_index_stays_master_without_banner(self, client, temp_db):
        """拦住：变体内容泄漏进主查看页。"""
        self._make_variant_with_marker(temp_db)
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "VARIANT_MARKER" not in html
        assert "变体：" not in html

    def test_variant_endpoint_404_for_unknown_id(self, client):
        assert client.get("/variant/99999").status_code == 404


class TestView:
    def test_view_renders_resume_data(self, client):
        """一次 GET 覆盖主要数据渲染：姓名/公司/other 标题/summary markdown。"""
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "Test User" in html
        assert "TestCorp" in html
        assert "Open Source" in html
        # summary 中 "**Backend**" 应渲染为 <strong>
        assert "<strong>Backend</strong>" in html

    def test_experience_header_shows_position(self, client):
        """经历头部格式「时间 — 公司 · 职位」；职位为空时不出现多余分隔符。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "TestCorp · Senior Backend Engineer" in html
        assert "FirstJob ·" not in html  # seed 中 FirstJob 职位为空

    def test_summary_skills_single_column_sections(self, client):
        """解析层 P1+P3（Web 端同步）：Summary/Skills 独立标题，无双栏 grid。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "<h2>Summary</h2>" in html
        assert "<h2>Skills</h2>" in html
        assert "intro-grid" not in html
        assert "<h2>Introduction</h2>" not in html

    def test_view_no_hidden_text(self, client):
        """隐形文字功能已下线（D11）：页面不得再出现隐藏载体 div。"""
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert not _find_hidden_divs(html), (
            "不应存在 style 同时含 color: 与 font-size: 的隐藏 div"
        )

    def test_name_not_in_contact_bar(self, client, temp_db):
        """Name 类联系人拆出为大标题，不应混入 contact-bar。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        m = re.search(r'<div class="contact-bar">(.*?)</div>', html, re.DOTALL)
        assert m, "contact-bar 区域应存在"
        contact_bar = m.group(1)
        # 用 DB 中实际值断言，不硬编码 seed
        name = _query_values(temp_db, "SELECT value FROM contact WHERE type = 'Name'")[0]
        assert name not in contact_bar
        #  sanity：contact-bar 里确有其他 main 联系人（区域提取有效）
        email = _query_values(
            temp_db, "SELECT value FROM contact WHERE category = 'main' AND type != 'Name'"
        )[0]
        assert email in contact_bar

    def test_link_contact_in_website_bar(self, client, temp_db):
        """category='link' 的联系人应渲染进 website-bar 区域。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        link_value = _query_values(
            temp_db, "SELECT value FROM contact WHERE category = 'link'"
        )[0]
        m = re.search(r'<div class="website-bar">(.*?)</div>', html, re.DOTALL)
        assert m, "存在 link 类联系人时应渲染 website-bar"
        assert link_value in m.group(1)

    def test_website_bar_absent_without_link_contacts(self, client, temp_db):
        """删除全部 link 类联系人后不应渲染 website-bar。"""
        conn = sqlite3.connect(temp_db)
        conn.execute("DELETE FROM contact WHERE category = 'link'")
        conn.commit()
        conn.close()
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert 'class="website-bar"' not in html

    def test_detail_anchor_contract(self, client, temp_db):
        """有 detail 的 experience/other：detail div id 与 header onclick 参数逐一配对、无重复。

        detail 为空的行不渲染折叠区（无箭头无 onclick），不在此契约范围内。
        """
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        for prefix, table in (("exp", "experience"), ("other", "other_info")):
            db_ids = sorted(
                _query_values(
                    temp_db,
                    f"SELECT id FROM {table} WHERE TRIM(detail_markdown) != ''",
                ),
                key=int,
            )
            div_ids = re.findall(rf'id="{prefix}-(\d+)"', html)
            onclick_ids = re.findall(rf"toggleDetail\('{prefix}-(\d+)'", html)
            # 无重复 id（重复 id 会让 toggleDetail 定位错乱）
            assert len(div_ids) == len(set(div_ids)), f"{prefix} detail div id 重复"
            assert len(onclick_ids) == len(set(onclick_ids)), f"{prefix} onclick id 重复"
            # div id 与 onclick 参数逐一配对，且与 DB 行一一对应
            assert sorted(div_ids, key=int) == [str(i) for i in db_ids]
            assert sorted(onclick_ids, key=int) == [str(i) for i in db_ids]

    def test_empty_detail_has_no_toggle(self, client, temp_db):
        """detail 为空的条目不渲染折叠箭头/onclick/detail div；有 detail 的保留。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        empty_id = _query_values(
            temp_db, "SELECT id FROM experience WHERE TRIM(detail_markdown) = ''"
        )[0]  # seed 中 FirstJob detail 为空
        assert f"toggleDetail('exp-{empty_id}'" not in html
        assert f'id="exp-{empty_id}"' not in html
        full_id = _query_values(
            temp_db, "SELECT id FROM experience WHERE TRIM(detail_markdown) != '' LIMIT 1"
        )[0]
        assert f"toggleDetail('exp-{full_id}'" in html
        assert f'id="exp-{full_id}"' in html

    def test_empty_db_returns_200(self, client, temp_db):
        """4 表全空时页面仍正常渲染（空简历不报错）。"""
        conn = sqlite3.connect(temp_db)
        for table in ("contact", "intro", "experience", "other_info"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
        conn.close()
        resp = client.get("/")
        assert resp.status_code == 200

    def test_contact_value_html_escaped(self, client, temp_db):
        """联系人值中的 < / & 应被转义为实体（拦误加 |safe）。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
            ("Alt", "a<b&c@example.com", 9, "main"),
        )
        conn.commit()
        conn.close()
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "a&lt;b&amp;c@example.com" in html
        assert "a<b&c@example.com" not in html

    def test_view_strips_duplicate_heading(self, client, temp_db):
        """detail 首行与公司名重复的 heading 应被剥离，不再渲染两遍标题。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
            ("2023.01 - 至今", "DupCorp", "dev", "# DupCorp\n- did stuff", 9),
        )
        conn.commit()
        conn.close()
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "<h1>DupCorp</h1>" not in html
        assert "did stuff" in html

    def test_view_hides_phone_contacts(self, client, temp_db):
        """Phone 类型联系人与 TUI 端对齐，Web 端不展示（防爬虫/隐私）。"""
        conn = sqlite3.connect(temp_db)
        conn.execute(
            "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
            ("Phone", "+86 138-0000-0000", 3, "main"),
        )
        conn.commit()
        conn.close()
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert "+86 138-0000-0000" not in html


class TestPdfDownload:
    """Web 端 PDF 下载：简略版 / 详细版分开导出，变体页下载对应快照。"""

    @staticmethod
    def _pdf_text(data: bytes) -> str:
        import pymupdf as fitz
        with fitz.open(stream=data, filetype="pdf") as doc:
            return "".join(page.get_text() for page in doc)

    def test_viewer_page_has_brief_and_full_links(self, client):
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert 'href="/pdf"' in html
        assert 'href="/pdf?detail=1"' in html

    def test_download_brief_pdf(self, client):
        resp = client.get("/pdf")
        assert resp.status_code == 200
        assert resp.mimetype == "application/pdf"
        assert "resume.pdf" in resp.headers["Content-Disposition"]
        assert resp.data.startswith(b"%PDF")
        text = self._pdf_text(resp.data)
        assert "TestCorp" in text
        assert "Performance tuning" not in text

    def test_download_full_pdf(self, client):
        resp = client.get("/pdf?detail=1")
        assert resp.status_code == 200
        assert "resume-detail.pdf" in resp.headers["Content-Disposition"]
        assert "Performance tuning" in self._pdf_text(resp.data)

    def test_variant_page_links_and_download_use_variant(self, client, temp_db):
        from cv_app.variants import apply_changes, create_variant

        vid = create_variant("acme-be", company="Acme", role="后端")
        origin = _query_values(
            temp_db,
            "SELECT id FROM experience WHERE variant_id IS NULL ORDER BY id LIMIT 1",
        )[0]
        apply_changes(vid, {"updates": [
            {"table": "experience", "origin_row_id": origin,
             "field": "summary", "value": "VARIANT_PDF_MARKER"},
        ]})

        html = client.get(f"/variant/{vid}").data.decode("utf-8")
        assert f'href="/variant/{vid}/pdf"' in html
        assert f'href="/variant/{vid}/pdf?detail=1"' in html

        resp = client.get(f"/variant/{vid}/pdf")
        assert resp.status_code == 200
        assert "VARIANT_PDF_MARKER" in self._pdf_text(resp.data)

    def test_unknown_variant_pdf_returns_404(self, client):
        assert client.get("/variant/99999/pdf").status_code == 404
