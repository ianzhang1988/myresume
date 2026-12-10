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
        names.discard("next")  # ?next= 精修回路的隐藏字段，非数据列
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
            "position": "Staff Engineer",
            "summary": "new summary",
            "detail_markdown": "## new detail",
            "sort_order": "4",
        },
        {
            "period": "2023.01 - 2024.01",
            "company": "NewCo",
            "position": "Staff Engineer",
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


# ---------- 变体审查面（/variants + diff + ?next= 精修回路） ----------


def _make_variant(temp_db, name="acme-be", change=None):
    """建变体；change=(origin_row_id, field, value) 时顺带 apply 一处改动。"""
    from cv_app.variants import apply_changes, create_variant

    vid = create_variant(name, company="Acme", role="后端")
    if change:
        origin, field, value = change
        apply_changes(vid, {"updates": [
            {"table": "experience", "origin_row_id": origin,
             "field": field, "value": value},
        ]})
    return vid


def _first_experience(temp_db):
    """取一条 master experience 的 (id, summary)。"""
    conn = sqlite3.connect(temp_db)
    row = conn.execute(
        "SELECT id, summary FROM experience WHERE variant_id IS NULL ORDER BY id LIMIT 1"
    ).fetchone()
    conn.close()
    return row


class TestVariantsIndex:
    def test_lists_variants_with_change_count(self, client, temp_db):
        origin, _ = _first_experience(temp_db)
        _make_variant(temp_db, "changed-one", change=(origin, "summary", "改过的"))
        _make_variant(temp_db, "clean-one")

        resp = client.get("/variants")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "changed-one" in html and "clean-one" in html
        # 改动条数列：changed-one 为 1，clean-one 为 0
        row_changed = re.search(r"changed-one.*?</tr>", html, re.DOTALL).group(0)
        assert "<td>1</td>" in row_changed
        row_clean = re.search(r"clean-one.*?</tr>", html, re.DOTALL).group(0)
        assert "<td>0</td>" in row_clean

    def test_empty_list_shows_cli_guidance(self, client):
        resp = client.get("/variants")
        assert resp.status_code == 200
        assert "variant create" in resp.data.decode("utf-8")

    def test_index_page_links_to_variants(self, client):
        resp = client.get("/")
        assert "/variants" in resp.data.decode("utf-8")


class TestVariantDiff:
    def test_diff_shows_changed_old_new_and_edit_link(self, client, temp_db):
        """diff 页是用户终审的唯一依据：旧值/新值/精修入口缺一不可。"""
        origin, old_summary = _first_experience(temp_db)
        vid = _make_variant(temp_db, change=(origin, "summary", "VARIANT_NEW_VALUE"))

        resp = client.get(f"/variants/{vid}/diff")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert old_summary in html
        assert "VARIANT_NEW_VALUE" in html
        assert f"/variants/{vid}/diff" in html  # 编辑链接带 ?next= 回跳

    def test_diff_clean_variant_shows_no_change(self, client, temp_db):
        vid = _make_variant(temp_db)
        resp = client.get(f"/variants/{vid}/diff")
        assert resp.status_code == 200
        assert "无改动" in resp.data.decode("utf-8")

    def test_diff_unknown_variant_redirects(self, client):
        resp = client.get("/variants/99999/diff")
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == "/variants"


class TestVariantDelete:
    def test_delete_removes_variant_and_keeps_master(self, client, temp_db):
        vid = _make_variant(temp_db)
        # 只统计 master 行（快照里含变体行）
        before_master = {
            t: sum(1 for r in _snapshot(temp_db, t) if r["variant_id"] is None)
            for t in ("intro", "experience", "other_info")
        }

        resp = client.post(f"/variants/{vid}/delete")
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == "/variants"

        assert _snapshot(temp_db, "variant") == []
        for t in ("intro", "experience", "other_info"):
            rows = _snapshot(temp_db, t)
            assert len(rows) == before_master[t]
            assert all(r["variant_id"] is None for r in rows)

    def test_delete_unknown_variant_flashes_error(self, client, temp_db):
        before = _counts(temp_db)
        resp = client.post("/variants/99999/delete")
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == "/variants"
        flashes = _get_flashes(client)
        assert flashes and flashes[-1][0] == "error"
        assert _counts(temp_db) == before


class TestNextRedirect:
    """?next= 精修回路：diff 页 → 编辑 → 保存回 diff 页；非法 next 不落 open redirect。"""

    def test_edit_form_carries_next_hidden_field(self, client, temp_db):
        vid = _make_variant(temp_db)
        from cv_app.variants import get_variant_rows
        row_id = get_variant_rows(vid)["experience"][0]["variant_row_id"]

        resp = client.get(f"/edit/experience/{row_id}?next=/variants/{vid}/diff")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert f'name="next" value="/variants/{vid}/diff"' in html

    def test_save_redirects_to_legal_next(self, client, temp_db):
        vid = _make_variant(temp_db)
        from cv_app.variants import get_variant_rows
        row = get_variant_rows(vid)["experience"][0]

        resp = client.post(f"/save/experience/{row['variant_row_id']}", data={
            "period": row["period"], "company": row["company"], "position": row["position"],
            "summary": "精修后的文本", "detail_markdown": row["detail_markdown"],
            "sort_order": str(row["sort_order"]),
            "next": f"/variants/{vid}/diff",
        })
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == f"/variants/{vid}/diff"
        # 保存确实落在变体行上
        rows = _snapshot(temp_db, "experience")
        target = [r for r in rows if r["id"] == row["variant_row_id"]][0]
        assert target["summary"] == "精修后的文本"
        assert target["variant_id"] == vid  # 表单不含 variant 列，归属不被覆盖

    def test_save_without_next_redirects_to_index(self, client, temp_db):
        contact_id = _get_contact_id(temp_db, "Email")
        resp = client.post(f"/save/contact/{contact_id}", data={
            "type": "Email", "value": "a@b.c", "sort_order": "1", "category": "main",
        })
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == "/"

    @pytest.mark.parametrize("evil", ["http://evil.com", "//evil.com"])
    def test_save_rejects_external_next(self, client, temp_db, evil):
        """open redirect 防护：外部/协议相对 URL 一律回首页。"""
        contact_id = _get_contact_id(temp_db, "Email")
        resp = client.post(f"/save/contact/{contact_id}", data={
            "type": "Email", "value": "a@b.c", "sort_order": "1", "category": "main",
            "next": evil,
        })
        assert resp.status_code == 302
        assert urlparse(resp.headers["Location"]).path == "/"


# ---------- 静态写作提示 + 写作指导按钮 ----------


class TestFieldHints:
    """静态提示：文案不是契约（只锁稳定关键词与结构），行为是——按字段/按 section_type 挂载。"""

    def test_experience_edit_has_hints(self, client, temp_db):
        conn = sqlite3.connect(temp_db)
        exp_id = conn.execute(
            "SELECT id FROM experience WHERE variant_id IS NULL LIMIT 1"
        ).fetchone()[0]
        conn.close()
        resp = client.get(f"/edit/experience/{exp_id}")
        html = resp.data.decode("utf-8")
        assert 'class="hint"' in html
        assert "量化" in html  # 稳定关键词，不锁整句

    def test_contact_edit_has_no_hints(self, client, temp_db):
        resp = client.get(f"/edit/contact/{_get_contact_id(temp_db, 'Email')}")
        assert 'class="hint"' not in resp.data.decode("utf-8")

    def test_intro_hint_switches_by_section_type(self, client, temp_db):
        """intro.content 提示按 section_type 区分：两条 hint 都渲染，JS 按选中值切换。"""
        conn = sqlite3.connect(temp_db)
        basic_id = conn.execute(
            "SELECT id FROM intro WHERE section_type = 'basic' LIMIT 1"
        ).fetchone()[0]
        conn.close()
        resp = client.get(f"/edit/intro/{basic_id}")
        html = resp.data.decode("utf-8")
        assert 'data-section="basic"' in html
        assert 'data-section="skills"' in html
        # 切换逻辑挂在 section_type select 上
        assert "section_type" in html and "hint-section" in html


class TestGuideRoute:
    def test_guide_renders_markdown_doc(self, client):
        """写作指导页：渲染 docs/ai-screening-guide.md（单一出处）。"""
        resp = client.get("/guide")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "<h2" in html  # markdown 已渲染为 HTML
        assert "断言" in html  # 指南核心概念关键词

    def test_editor_pages_link_to_guide(self, client, temp_db):
        assert "/guide" in client.get("/").data.decode("utf-8")
        edit_html = client.get(f"/edit/contact/{_get_contact_id(temp_db, 'Email')}").data.decode("utf-8")
        assert "/guide" in edit_html


class TestPreviewRoute:
    """/preview：编辑器防抖预览的服务端权威渲染（与查看器同一个 markdown 库）。"""

    def test_renders_markdown_fragment(self, client):
        resp = client.post("/preview", data={"text": "**加粗** 和\n\n1. 有序\n2. 列表"})
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")
        assert "<strong>加粗</strong>" in html
        assert "<ol>" in html and html.count("<li>") == 2

    def test_nested_list_matches_server_semantics(self, client):
        """4 空格缩进嵌套子列表——本地 JS 预览对齐的正是这套语义。"""
        resp = client.post("/preview", data={"text": "1. 一\n    - 子项\n2. 二"})
        html = resp.data.decode("utf-8")
        assert "<ul>" in html and "子项" in html

    def test_empty_text_returns_empty(self, client):
        resp = client.post("/preview", data={"text": ""})
        assert resp.status_code == 200
        assert resp.data.decode("utf-8").strip() == ""
