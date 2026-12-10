"""Tests for variant 数据层与服务层（migration 2 / cv_app.variants / 编辑器 master 过滤）。"""

import sqlite3

import pytest

import cv_app.database as db_module
from cv_app.database import (
    get_experiences,
    get_intros,
    get_other_infos,
    init_schema,
    VARIANT_TABLES,
)
from cv_app.variants import (
    apply_changes,
    create_variant,
    delete_variant,
    get_diff,
    get_variant,
    list_variants,
)
from cv_app.web_editor import app as editor_app


def _query(db_path, sql, params=()):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def _variant_row_count(db_path) -> int:
    return sum(
        _query(db_path, f"SELECT COUNT(*) AS c FROM {t} WHERE variant_id IS NOT NULL")[0]["c"]
        for t in VARIANT_TABLES
    )


def _master_counts(db_path) -> dict:
    return {
        t: _query(db_path, f"SELECT COUNT(*) AS c FROM {t} WHERE variant_id IS NULL")[0]["c"]
        for t in VARIANT_TABLES
    }


# ---------- migration 2 ----------

def test_migration_2_fresh_db_has_variant_schema(temp_db):
    """新建库直接是最新结构：variant 表 + 三表两个新列 + 版本号 2。

    拦住：migration 未注册/基础建表脚本漏列导致新库缺结构。
    """
    conn = sqlite3.connect(temp_db)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "variant" in tables
    for t in VARIANT_TABLES:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
        assert {"variant_id", "origin_row_id"} <= cols
    version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    conn.close()
    assert version == 3


def test_migration_2_upgrades_v1_db(tmp_path, monkeypatch):
    """v1 旧库升级：列补齐、旧数据原样保留、版本号到 2。

    拦住：ALTER 漏表、升级丢数据、版本号不写。
    """
    db_path = str(tmp_path / "old.db")
    conn = sqlite3.connect(db_path)
    # 手工构造 v1 旧结构（无 variant 表、无新列）
    conn.executescript("""
        CREATE TABLE contact (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL, value TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            category TEXT NOT NULL DEFAULT 'main'
        );
        CREATE TABLE intro (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            section_type TEXT NOT NULL, content TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE experience (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL, company TEXT NOT NULL,
            summary TEXT NOT NULL, detail_markdown TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE other_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, summary TEXT NOT NULL,
            detail_markdown TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE schema_version (version INTEGER PRIMARY KEY);
        INSERT INTO schema_version (version) VALUES (1);
        INSERT INTO experience (period, company, summary, detail_markdown, sort_order)
            VALUES ('2020 - 2022', 'OldCorp', '旧数据', 'detail', 0);
    """)
    conn.commit()
    conn.close()

    monkeypatch.setattr(db_module, "DB_PATH", db_path)
    init_schema()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    for t in VARIANT_TABLES:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
        assert {"variant_id", "origin_row_id"} <= cols
    row = conn.execute("SELECT * FROM experience").fetchone()
    assert row["company"] == "OldCorp"
    assert row["variant_id"] is None
    version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    conn.close()
    assert version == 3


# ---------- create_variant ----------

def test_create_variant_snapshots_master(temp_db):
    """create 是纯快照：三表行数与 master 一致、origin_row_id 指向源行、master 不被污染。

    拦住：漏表复制、origin 映射错、getter 默认把变体行混进 master。
    """
    master_counts = _master_counts(temp_db)
    vid = create_variant("acme", company="Acme", role="后端", jd_text="JD 原文")

    variant = get_variant(vid)
    assert variant["name"] == "acme"
    assert variant["company"] == "Acme"
    assert variant["jd_text"] == "JD 原文"

    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    for t in VARIANT_TABLES:
        vrows = conn.execute(
            f"SELECT origin_row_id FROM {t} WHERE variant_id = ?", (vid,)
        ).fetchall()
        assert len(vrows) == master_counts[t]
        master_ids = {
            r[0] for r in conn.execute(f"SELECT id FROM {t} WHERE variant_id IS NULL")
        }
        assert {r["origin_row_id"] for r in vrows} == master_ids
    conn.close()

    # 默认 getter 只见 master；传 variant_id 只见变体快照
    assert len(get_experiences()) == master_counts["experience"]
    assert len(get_experiences(variant_id=vid)) == master_counts["experience"]
    assert len(get_intros(variant_id=vid)) == master_counts["intro"]
    assert len(get_other_infos(variant_id=vid)) == master_counts["other_info"]


def test_create_variant_rejects_duplicate_name(temp_db):
    """重名报错且不产生第二个变体。拦住：UNIQUE 冲突未翻译、部分写入。"""
    create_variant("dup")
    with pytest.raises(ValueError):
        create_variant("dup")
    assert len(list_variants()) == 1


def test_create_variant_rejects_empty_name(temp_db):
    with pytest.raises(ValueError):
        create_variant("   ")
    assert list_variants() == []


# ---------- apply_changes ----------

def _first_experience_origin(temp_db) -> int:
    return _query(
        temp_db, "SELECT id FROM experience WHERE variant_id IS NULL ORDER BY id LIMIT 1"
    )[0]["id"]


def test_apply_changes_updates_variant_only(temp_db):
    """apply 只改变体行，master 原行不动。

    拦住：UPDATE 打错目标（误改 master 是本项目最不能接受的事故）。
    """
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    old_summary = _query(
        temp_db, "SELECT summary FROM experience WHERE id = ?", (origin_id,)
    )[0]["summary"]

    result = apply_changes(vid, {
        "updates": [
            {"table": "experience", "origin_row_id": origin_id,
             "field": "summary", "value": "微服务化重构，QPS 提升 3 倍",
             "reason": "对齐 JD"},
        ]
    })

    assert result["applied"] == [
        {"table": "experience", "origin_row_id": origin_id,
         "field": "summary", "reason": "对齐 JD"}
    ]
    vrow = _query(
        temp_db,
        "SELECT summary FROM experience WHERE variant_id = ? AND origin_row_id = ?",
        (vid, origin_id),
    )[0]
    assert vrow["summary"] == "微服务化重构，QPS 提升 3 倍"
    mrow = _query(temp_db, "SELECT summary FROM experience WHERE id = ?", (origin_id,))[0]
    assert mrow["summary"] == old_summary


@pytest.mark.parametrize("bad_update", [
    {"table": "contact", "origin_row_id": 1, "field": "value", "value": "x"},
    {"table": "experience", "origin_row_id": 1, "field": "variant_id", "value": "1"},
    {"table": "experience", "origin_row_id": 999999, "field": "summary", "value": "x"},
    {"table": "experience", "origin_row_id": 1, "field": "summary", "value": 123},
])
def test_apply_changes_rolls_back_on_invalid_update(temp_db, bad_update):
    """任一条不合法则整体回滚，前面的合法更新也不落库。

    拦住：部分写入（审批物与库内状态不一致）。
    """
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    before = _query(
        temp_db,
        "SELECT summary FROM experience WHERE variant_id = ? AND origin_row_id = ?",
        (vid, origin_id),
    )[0]["summary"]

    changes = {
        "updates": [
            {"table": "experience", "origin_row_id": origin_id,
             "field": "summary", "value": "合法更新"},
            bad_update,
        ]
    }
    with pytest.raises(ValueError):
        apply_changes(vid, changes)

    after = _query(
        temp_db,
        "SELECT summary FROM experience WHERE variant_id = ? AND origin_row_id = ?",
        (vid, origin_id),
    )[0]["summary"]
    assert after == before


def test_apply_changes_is_idempotent(temp_db):
    """同一 changes 重复应用结果一致（agent 重写一版再 apply 的场景）。"""
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    changes = {"updates": [
        {"table": "experience", "origin_row_id": origin_id,
         "field": "summary", "value": "幂等更新"},
    ]}
    r1 = apply_changes(vid, changes)
    r2 = apply_changes(vid, changes)
    assert r1 == r2
    vrow = _query(
        temp_db,
        "SELECT summary FROM experience WHERE variant_id = ? AND origin_row_id = ?",
        (vid, origin_id),
    )[0]
    assert vrow["summary"] == "幂等更新"


def test_apply_changes_keyword_check(temp_db):
    """关键词复验：变体文本中有的词 found=True，没有的被如实标出。

    拦住：复验逻辑接错文本源（如查了 master 而非变体）。
    """
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    result = apply_changes(vid, {
        "updates": [
            {"table": "experience", "origin_row_id": origin_id,
             "field": "summary", "value": "使用 Kubernetes 完成容器化改造"},
        ],
        "keywords": ["kubernetes", "不存在的词"],
    })
    check = {k["keyword"]: k["found"] for k in result["keyword_check"]}
    assert check["kubernetes"] is True   # 大小写不敏感
    assert check["不存在的词"] is False


# ---------- delete_variant ----------

def test_delete_variant_removes_only_variant_rows(temp_db):
    """删除变体清空其三表行，master 一行不少。拦住：级联误删 master。"""
    master_counts = _master_counts(temp_db)
    vid = create_variant("v1")
    delete_variant(vid)
    assert _variant_row_count(temp_db) == 0
    assert _master_counts(temp_db) == master_counts
    with pytest.raises(ValueError):
        get_variant("v1")


def test_delete_variant_not_found(temp_db):
    with pytest.raises(ValueError):
        delete_variant(999999)


# ---------- get_diff / list_variants ----------

def test_get_diff_changed_added_deleted(temp_db):
    """diff 三态识别：字段级改动、变体新增行、master 有而变体缺失的行。

    拦住：配对逻辑错（diff 页是用户终审的唯一依据，配错对等于误导审批）。
    """
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    apply_changes(vid, {"updates": [
        {"table": "experience", "origin_row_id": origin_id,
         "field": "summary", "value": "改过的简介"},
    ]})

    conn = sqlite3.connect(temp_db)
    # 变体新增行（origin_row_id 为 NULL）
    conn.execute(
        "INSERT INTO other_info (title, summary, detail_markdown, sort_order, variant_id, origin_row_id)"
        " VALUES ('新板块', 's', 'd', 99, ?, NULL)",
        (vid,),
    )
    # 删掉另一条变体行，使其 master 源行成为「变体缺失」
    other_origin = _query(
        temp_db,
        "SELECT origin_row_id FROM experience WHERE variant_id = ? AND origin_row_id != ? LIMIT 1",
        (vid, origin_id),
    )[0]["origin_row_id"]
    conn.execute(
        "DELETE FROM experience WHERE variant_id = ? AND origin_row_id = ?",
        (vid, other_origin),
    )
    conn.commit()
    conn.close()

    diff = get_diff(vid)

    assert len(diff["changed"]) == 1
    ch = diff["changed"][0]
    assert ch["table"] == "experience"
    assert ch["origin_row_id"] == origin_id
    assert ch["field"] == "summary"
    assert ch["new"] == "改过的简介"
    assert ch["old"] != "改过的简介"

    assert len(diff["added"]) == 1
    assert diff["added"][0]["table"] == "other_info"
    assert diff["added"][0]["row"]["title"] == "新板块"

    assert len(diff["deleted"]) == 1
    assert diff["deleted"][0]["table"] == "experience"
    assert diff["deleted"][0]["origin_row_id"] == other_origin


def test_list_variants_reports_change_count(temp_db):
    """列表带改动条数（/variants 列表页的数据源）。"""
    v1 = create_variant("v1")
    create_variant("v2")
    origin_id = _first_experience_origin(temp_db)
    apply_changes(v1, {"updates": [
        {"table": "experience", "origin_row_id": origin_id,
         "field": "summary", "value": "x"},
    ]})
    variants = {v["name"]: v for v in list_variants()}
    assert variants["v1"]["change_count"] == 1
    assert variants["v2"]["change_count"] == 0


# ---------- get_variant_rows（variant show 数据源） ----------

def test_get_variant_rows_returns_origin_ids_and_content(temp_db):
    """agent 写 changes.json 的行寻址来源：origin_row_id 与当前内容齐全。

    拦住：show 漏 origin_row_id（agent 无法构造 updates）或漏字段。
    """
    from cv_app.variants import get_variant_rows

    vid = create_variant("v1")
    rows = get_variant_rows(vid)
    assert set(rows) == set(VARIANT_TABLES)
    master_ids = {
        r["id"] for r in _query(temp_db, "SELECT id FROM experience WHERE variant_id IS NULL")
    }
    assert {r["origin_row_id"] for r in rows["experience"]} == master_ids
    for r in rows["experience"]:
        assert {"variant_row_id", "origin_row_id", "period", "company", "position",
                "summary", "detail_markdown", "sort_order"} <= set(r)
    with pytest.raises(ValueError):
        get_variant_rows(999999)


# ---------- 编辑器主页 master 过滤 ----------

def test_editor_index_hides_variant_rows(temp_db):
    """编辑器主页永不显示变体行（防御与 migration 同批上线）。

    拦住：变体行污染主列表导致用户在 master 上误操作。
    """
    vid = create_variant("v1")
    origin_id = _first_experience_origin(temp_db)
    apply_changes(vid, {"updates": [
        {"table": "experience", "origin_row_id": origin_id,
         "field": "summary", "value": "VARIANT_ONLY_MARKER"},
    ]})

    editor_app.config["TESTING"] = True
    client = editor_app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "VARIANT_ONLY_MARKER" not in html
