"""Tests for cv_app.web_editor."""

import re
import sqlite3
from urllib.parse import urlparse

import pytest

from cv_app.web_editor import app, TABLE_SCHEMAS

TABLES = ["contact", "intro", "experience", "other_info"]


def _get_contact_id(temp_db, type_val: str) -> int:
    """Query the temp database for a contact id by type."""
    conn = sqlite3.connect(temp_db)
    cur = conn.cursor()
    cur.execute("SELECT id FROM contact WHERE type = ?", (type_val,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else -1


def _snapshot(db_path, table: str) -> list[dict]:
    """直查 DB 取某表全部行（dict 列表），用于前后状态对比。"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]
    conn.close()
    return rows


def _counts(db_path) -> dict:
    """直查 DB 取 4 表行数，用于断言"DB 无变化"。"""
    conn = sqlite3.connect(db_path)
    result = {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES
    }
    conn.close()
    return result


def _get_flashes(client) -> list:
    """从 session 读取 flash 消息（[category, message] 列表）。"""
    with client.session_transaction() as sess:
        return sess.get("_flashes", [])


def _assert_prg(client, resp, flash_category: str):
    """PRG 契约：302 + Location 指向 index + flash 类别正确。"""
    assert resp.status_code == 302
    assert urlparse(resp.headers["Location"]).path == "/"
    flashes = _get_flashes(client)
    assert flashes, "写操作应产生 flash 消息"
    assert flashes[-1][0] == flash_category


@pytest.fixture
def client(temp_db):
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


class TestIndexRoute:
    def test_returns_200(self, client):
        resp = client.get("/")
        assert resp.status_code == 200

    def test_textarea_values_rendered_in_pre(self, client):
        """结构契约：textarea 类型列的值渲染在 <pre> 中（保留换行可读）。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        pre_blocks = re.findall(r"<pre>(.*?)</pre>", html, re.DOTALL)
        # seed 的 intro.content（textarea 列）应出现在某个 <pre> 块中
        assert any("**Location:** Beijing" in block for block in pre_blocks)

    def test_delete_uses_post_form(self, client):
        """结构契约：删除操作必须是 POST form（防 GET 误删/爬虫误触）。"""
        resp = client.get("/")
        html = resp.data.decode("utf-8")
        assert re.search(r'<form[^>]*method="post"[^>]*action="[^"]*/delete/', html)


class TestAddRoute:
    @pytest.mark.parametrize("table", list(TABLE_SCHEMAS))
    def test_add_form_fields_match_schema(self, client, table):
        """表单契约：每个控件 name 与 TABLE_SCHEMAS 列逐一对齐。

        拦住模板 name 拼错导致 request.form.get 静默落空串的 bug。
        """
        resp = client.get(f"/add/{table}")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        names = set(
            re.findall(r'<(?:input|select|textarea)[^>]*\bname="([^"]+)"', html)
        )
        names.discard("id")
        assert names == set(TABLE_SCHEMAS[table]["columns"]) - {"id"}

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


# S2 写路径：各表新增后直查 DB，断言行存在且各列值与表单一致
CREATE_CASES = [
    (
        "contact",
        {"type": "Phone", "value": "1234567890", "sort_order": "3", "category": "link"},
        {"type": "Phone", "value": "1234567890", "sort_order": 3, "category": "link"},
        ("value", "1234567890"),
    ),
    (
        "intro",
        {"section_type": "skills", "content": "- Rust\n- SQL", "sort_order": "5"},
        {"section_type": "skills", "content": "- Rust\n- SQL", "sort_order": 5},
        ("content", "- Rust\n- SQL"),
    ),
    (
        "experience",
        {
            "period": "2023.01 - 2024.01",
            "company": "NewCo",
            "summary": "new summary",
            "detail_markdown": "## new detail",
            "sort_order": "4",
        },
        {
            "period": "2023.01 - 2024.01",
            "company": "NewCo",
            "summary": "new summary",
            "detail_markdown": "## new detail",
            "sort_order": 4,
        },
        ("company", "NewCo"),
    ),
    (
        "other_info",
        {
            "title": "Awards",
            "summary": "award summary",
            "detail_markdown": "award detail",
            "sort_order": "7",
        },
        {
            "title": "Awards",
            "summary": "award summary",
            "detail_markdown": "award detail",
            "sort_order": 7,
        },
        ("title", "Awards"),
    ),
]


class TestSaveRoute:
    @pytest.mark.parametrize(
        "table,form,expected,marker",
        CREATE_CASES,
        ids=[c[0] for c in CREATE_CASES],
    )
    def test_create_record_persists_to_db(self, client, temp_db, table, form, expected, marker):
        """新增后直查 DB：行存在且各列值与表单一致（number 列以整数入库）。"""
        resp = client.post(f"/save/{table}/0", data=form)
        _assert_prg(client, resp, "success")
        col, val = marker
        rows = [r for r in _snapshot(temp_db, table) if r[col] == val]
        assert len(rows) == 1
        row = rows[0]
        for k, v in expected.items():
            assert row[k] == v, f"{table}.{k} 应为 {v!r}，实际 {row[k]!r}"

    def test_update_only_affects_target_row(self, client, temp_db):
        """更新后直查 DB：目标行已更新，同表其他行完全不变。

        拦住 WHERE 丢失导致全表更新的 bug。
        """
        email_id = _get_contact_id(temp_db, "Email")
        before = _snapshot(temp_db, "contact")
        resp = client.post(
            f"/save/contact/{email_id}",
            data={"type": "Email", "value": "updated@example.com", "sort_order": "1", "category": "main"},
        )
        _assert_prg(client, resp, "success")
        after = _snapshot(temp_db, "contact")
        assert len(after) == len(before)
        target = next(r for r in after if r["id"] == email_id)
        assert target["value"] == "updated@example.com"
        # 其他行逐字段不变
        others_after = {r["id"]: r for r in after if r["id"] != email_id}
        others_before = {r["id"]: r for r in before if r["id"] != email_id}
        assert others_after == others_before

    def test_empty_sort_order_saved_as_integer_zero(self, client, temp_db):
        """清空的 number 输入框应以整数 0 入库，而不是空串。"""
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "000", "sort_order": "", "category": "main"},
        )
        _assert_prg(client, resp, "success")
        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT sort_order, typeof(sort_order) FROM contact WHERE value = '000'"
        ).fetchone()
        conn.close()
        assert row is not None
        assert row[0] == 0
        assert row[1] == "integer"

    def test_non_integer_sort_order_rejected(self, client, temp_db):
        """非整数 sort_order 应拒绝保存（flash error 且不产生新行）。"""
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "111", "sort_order": "abc", "category": "main"},
        )
        _assert_prg(client, resp, "error")
        rows = [r for r in _snapshot(temp_db, "contact") if r["value"] == "111"]
        assert rows == []

    def test_database_error_shows_flash(self, client, temp_db):
        """非法 category 触发真实 CHECK 约束（sqlite3.IntegrityError）：
        不 500、flash 报失败、DB 无新增行。"""
        before = _snapshot(temp_db, "contact")
        resp = client.post(
            "/save/contact/0",
            data={"type": "Phone", "value": "123", "sort_order": "9", "category": "bogus"},
        )
        assert resp.status_code == 302  # 不 500
        flashes = _get_flashes(client)
        assert flashes and flashes[-1][0] == "error"
        # 全文件唯一保留的措辞断言（安全关键：DB 错误必须让用户感知保存失败）
        assert "保存失败" in flashes[-1][1]
        assert _snapshot(temp_db, "contact") == before

    def test_sql_injection_value_stored_verbatim(self, client, temp_db):
        """SQL 注入串应作为普通字符串落库，且表不被破坏。"""
        payload = '\'"; DROP TABLE contact;--'
        resp = client.post(
            "/save/contact/0",
            data={"type": "Evil", "value": payload, "sort_order": "9", "category": "main"},
        )
        assert resp.status_code == 302
        conn = sqlite3.connect(temp_db)
        row = conn.execute("SELECT value FROM contact WHERE type = 'Evil'").fetchone()
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        conn.close()
        assert row is not None
        assert row[0] == payload  # 值原样落库
        assert "contact" in tables  # 表仍存在

    def test_saved_value_html_escaped_on_render(self, client, temp_db):
        """服务端转义：恶意 HTML 值渲染到 index/edit 页时必须转义。"""
        payload = "<script>alert(1)</script>"
        client.post(
            "/save/contact/0",
            data={"type": "Xss", "value": payload, "sort_order": "9", "category": "main"},
        )
        new_id = _get_contact_id(temp_db, "Xss")
        assert new_id != -1
        escaped = "&lt;script&gt;alert(1)&lt;/script&gt;"
        for url in ("/", f"/edit/contact/{new_id}"):
            html = client.get(url).data.decode("utf-8")
            assert escaped in html, f"{url} 未转义输出"
            assert payload not in html, f"{url} 输出了原始恶意串"

    def test_save_nonexistent_id_is_noop(self, client, temp_db):
        """现状固定：UPDATE 不存在的 id 命中 0 行，DB 无变化。

        注意：当前实现对此仍 flash success（未校验 rowcount），
        此处如实固定现状行为，若未来修复应同步更新本用例。
        """
        before = _snapshot(temp_db, "contact")
        resp = client.post(
            "/save/contact/9999",
            data={"type": "Ghost", "value": "ghost", "sort_order": "1", "category": "main"},
        )
        _assert_prg(client, resp, "success")
        assert _snapshot(temp_db, "contact") == before


class TestDeleteRoute:
    def test_delete_removes_only_target_row(self, client, temp_db):
        """删除后直查 DB：目标行不存在，其他行不受影响。"""
        github_id = _get_contact_id(temp_db, "GitHub")
        before = _snapshot(temp_db, "contact")
        resp = client.post(f"/delete/contact/{github_id}")
        _assert_prg(client, resp, "success")
        after = _snapshot(temp_db, "contact")
        assert all(r["id"] != github_id for r in after)
        assert {r["id"]: r for r in after} == {
            r["id"]: r for r in before if r["id"] != github_id
        }

    def test_delete_nonexistent_id_is_noop(self, client, temp_db):
        """现状固定：DELETE 不存在的 id 无效果（当前实现仍 flash success，如实固定）。"""
        before = _snapshot(temp_db, "contact")
        resp = client.post("/delete/contact/9999")
        _assert_prg(client, resp, "success")
        assert _snapshot(temp_db, "contact") == before


class TestTableWhitelist:
    """表名白名单：非法表名（含 sqlite_master 这类真实表）一律拒绝且 DB 无变化。"""

    @pytest.mark.parametrize("table_name", ["unknown", "sqlite_master"])
    @pytest.mark.parametrize(
        "method,url",
        [
            ("get", "/add/{t}"),
            ("get", "/edit/{t}/1"),
            ("post", "/save/{t}/0"),
            ("post", "/delete/{t}/1"),
        ],
    )
    def test_invalid_table_rejected(self, client, temp_db, method, url, table_name):
        before = _counts(temp_db)
        full_url = url.format(t=table_name)
        if method == "post":
            resp = client.post(full_url, data={"x": "y"})
        else:
            resp = client.get(full_url)
        assert resp.status_code == 302
        assert _counts(temp_db) == before  # DB 无变化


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
