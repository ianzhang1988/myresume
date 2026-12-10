"""变体（variant）服务层：所有变体读写操作的唯一入口。

定位：per-JD 定制简历的载体。master（主简历库）永远是全真完整版；
每个变体 = master 的冻结快照 + 对齐改动（快照模型，非差异式）。

设计约定（reviews/tmp_design_notes.md §3）：
- CLI / Flask 路由均为本模块的薄壳，不各自写 SQL，校验只在此处做
- 所有写操作单事务，任一校验失败整体回滚
- 业务错误抛 ValueError（中文消息），由调用方翻译展示
"""

import sqlite3
from typing import Optional, Union

from .database import get_db, VARIANT_TABLES

# 各表可复制的业务列（不含 id / variant_id / origin_row_id）
_TABLE_COLUMNS = {
    "intro": ["section_type", "content", "sort_order"],
    "experience": ["period", "company", "position", "summary", "detail_markdown", "sort_order"],
    "other_info": ["title", "summary", "detail_markdown", "sort_order"],
}

# apply_changes 允许更新的字段（id / variant_id / origin_row_id 不可改）
_EDITABLE_FIELDS = {table: set(cols) for table, cols in _TABLE_COLUMNS.items()}

# 关键词复验时参与拼接的文本列（sort_order 无文本语义）
_TEXT_FIELDS = {
    "intro": ["content"],
    "experience": ["period", "company", "position", "summary", "detail_markdown"],
    "other_info": ["title", "summary", "detail_markdown"],
}


def get_variant(ref: Union[int, str]) -> dict:
    """按 id（int）或 name（str）解析变体，不存在抛 ValueError。"""
    with get_db() as conn:
        if isinstance(ref, int):
            row = conn.execute("SELECT * FROM variant WHERE id = ?", (ref,)).fetchone()
        else:
            row = conn.execute("SELECT * FROM variant WHERE name = ?", (ref,)).fetchone()
    if row is None:
        raise ValueError(f"变体不存在: {ref}")
    return dict(row)


def create_variant(
    name: str,
    company: Optional[str] = None,
    role: Optional[str] = None,
    jd_text: Optional[str] = None,
    note: Optional[str] = None,
) -> int:
    """创建变体：master 三表的纯快照（零修改），返回 variant id。"""
    if not name or not name.strip():
        raise ValueError("变体名称不能为空")

    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO variant (name, company, role, jd_text, note) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), company, role, jd_text, note),
            )
            variant_id = cur.lastrowid

            for table in VARIANT_TABLES:
                cols = _TABLE_COLUMNS[table]
                col_list = ", ".join(cols)
                rows = conn.execute(
                    f"SELECT id, {col_list} FROM {table} WHERE variant_id IS NULL"
                ).fetchall()
                insert_sql = (
                    f"INSERT INTO {table} ({col_list}, variant_id, origin_row_id) "
                    f"VALUES ({', '.join('?' for _ in cols)}, ?, ?)"
                )
                conn.executemany(
                    insert_sql,
                    [[row[c] for c in cols] + [variant_id, row["id"]] for row in rows],
                )

            conn.commit()
            return variant_id
        except sqlite3.IntegrityError:
            conn.rollback()
            raise ValueError(f"变体名称已存在: {name}")
        except Exception:
            conn.rollback()
            raise


def apply_changes(variant_id: int, changes: dict) -> dict:
    """应用已批准的改动集（changes.json），单事务，失败整体回滚。

    changes schema（v1 仅 updates）：
        {"updates": [{"table", "origin_row_id", "field", "value", "reason"?}],
         "keywords": [...]?}

    返回 {"applied": [...], "keyword_check": [{"keyword", "found"}]}。
    幂等：同一 changes 重复应用结果相同。
    """
    get_variant(variant_id)  # 不存在则抛 ValueError

    if not isinstance(changes, dict):
        raise ValueError("changes 必须是 JSON 对象")
    updates = changes.get("updates", [])
    if not isinstance(updates, list):
        raise ValueError("changes.updates 必须是数组")

    # 先全量校验，再统一执行：任何一条不合法都不产生写入
    validated = []
    for i, u in enumerate(updates):
        if not isinstance(u, dict):
            raise ValueError(f"updates[{i}] 必须是对象")
        table = u.get("table")
        if table not in _EDITABLE_FIELDS:
            raise ValueError(f"updates[{i}]: 不允许的表: {table}")
        field = u.get("field")
        if field not in _EDITABLE_FIELDS[table]:
            raise ValueError(f"updates[{i}]: 表 {table} 不允许更新字段: {field}")
        origin_row_id = u.get("origin_row_id")
        if not isinstance(origin_row_id, int):
            raise ValueError(f"updates[{i}]: origin_row_id 必须是整数")
        value = u.get("value")
        if not isinstance(value, str):
            raise ValueError(f"updates[{i}]: value 必须是字符串")
        validated.append((table, field, origin_row_id, value, u.get("reason")))

    with get_db() as conn:
        try:
            applied = []
            for table, field, origin_row_id, value, reason in validated:
                row = conn.execute(
                    f"SELECT id FROM {table} WHERE variant_id = ? AND origin_row_id = ?",
                    (variant_id, origin_row_id),
                ).fetchone()
                if row is None:
                    raise ValueError(
                        f"变体 {variant_id} 中不存在 {table} 表 origin_row_id={origin_row_id} 的行"
                    )
                conn.execute(
                    f"UPDATE {table} SET {field} = ? WHERE id = ?",
                    (value, row["id"]),
                )
                entry = {"table": table, "origin_row_id": origin_row_id, "field": field}
                if reason:
                    entry["reason"] = reason
                applied.append(entry)

            # 关键词复验：在应用后的变体全文中检查关键词出现情况
            keyword_check = []
            keywords = changes.get("keywords", [])
            if keywords:
                if not isinstance(keywords, list):
                    raise ValueError("changes.keywords 必须是数组")
                full_text = _variant_text(conn, variant_id).lower()
                for kw in keywords:
                    keyword_check.append(
                        {"keyword": kw, "found": str(kw).lower() in full_text}
                    )

            conn.commit()
            return {"applied": applied, "keyword_check": keyword_check}
        except Exception:
            conn.rollback()
            raise


def delete_variant(variant_id: int) -> None:
    """删除变体及其在三表中的全部行，master 不受影响。"""
    get_variant(variant_id)  # 不存在则抛 ValueError
    with get_db() as conn:
        try:
            for table in VARIANT_TABLES:
                conn.execute(f"DELETE FROM {table} WHERE variant_id = ?", (variant_id,))
            conn.execute("DELETE FROM variant WHERE id = ?", (variant_id,))
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def get_diff(variant_id: int) -> dict:
    """变体与 master 的字段级差异（按 origin_row_id 配对）。

    返回：
        changed: [{table, origin_row_id, variant_row_id, field, old, new}]
        added:   [{table, variant_row_id, row}]      变体新增行（origin_row_id IS NULL）
        deleted: [{table, origin_row_id, row}]       master 有而变体未引用的行
    """
    get_variant(variant_id)  # 不存在则抛 ValueError

    changed, added, deleted = [], [], []
    with get_db() as conn:
        for table in VARIANT_TABLES:
            cols = _TABLE_COLUMNS[table]
            col_list = ", ".join(cols)
            master_rows = {
                r["id"]: r
                for r in conn.execute(
                    f"SELECT id, {col_list} FROM {table} WHERE variant_id IS NULL"
                ).fetchall()
            }
            variant_rows = conn.execute(
                f"SELECT id, origin_row_id, {col_list} FROM {table} WHERE variant_id = ?",
                (variant_id,),
            ).fetchall()

            referenced_origins = set()
            for vrow in variant_rows:
                origin_id = vrow["origin_row_id"]
                if origin_id is None:
                    added.append(
                        {"table": table, "variant_row_id": vrow["id"],
                         "row": {c: vrow[c] for c in cols}}
                    )
                    continue
                referenced_origins.add(origin_id)
                mrow = master_rows.get(origin_id)
                if mrow is None:
                    # master 源行已被删除：视为「master 侧已删除的遗留行」，
                    # 不参与字段比对，归入 added 供人工处置
                    added.append(
                        {"table": table, "variant_row_id": vrow["id"],
                         "row": {c: vrow[c] for c in cols}}
                    )
                    continue
                for c in cols:
                    if vrow[c] != mrow[c]:
                        changed.append(
                            {"table": table, "origin_row_id": origin_id,
                             "variant_row_id": vrow["id"], "field": c,
                             "old": mrow[c], "new": vrow[c]}
                        )

            for mid, mrow in master_rows.items():
                if mid not in referenced_origins:
                    deleted.append(
                        {"table": table, "origin_row_id": mid,
                         "row": {c: mrow[c] for c in cols}}
                    )

    return {"changed": changed, "added": added, "deleted": deleted}


def list_variants() -> list:
    """全部变体（按创建时间倒序），每个附带改动条数。"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM variant ORDER BY created_at DESC, id DESC").fetchall()
    variants = [dict(r) for r in rows]
    for v in variants:
        diff = get_diff(v["id"])
        v["change_count"] = (
            len(diff["changed"]) + len(diff["added"]) + len(diff["deleted"])
        )
    return variants


def get_variant_rows(variant_id: int) -> dict:
    """变体三表全部行（含 origin_row_id），供 `variant show` 使用。

    agent 写 changes.json 前用它获取行寻址信息（origin_row_id）与当前内容。
    返回 {table: [{"variant_row_id", "origin_row_id", ...业务列}]}。
    """
    get_variant(variant_id)  # 不存在则抛 ValueError
    result = {}
    with get_db() as conn:
        for table in VARIANT_TABLES:
            cols = _TABLE_COLUMNS[table]
            rows = conn.execute(
                f"SELECT id AS variant_row_id, origin_row_id, {', '.join(cols)} "
                f"FROM {table} WHERE variant_id = ? ORDER BY sort_order, id",
                (variant_id,),
            ).fetchall()
            result[table] = [dict(r) for r in rows]
    return result


def _variant_text(conn, variant_id: int) -> str:
    """拼接变体三表全部文本内容，供关键词复验。"""
    parts = []
    for table in VARIANT_TABLES:
        cols = _TEXT_FIELDS[table]
        rows = conn.execute(
            f"SELECT {', '.join(cols)} FROM {table} WHERE variant_id = ?",
            (variant_id,),
        ).fetchall()
        for r in rows:
            parts.extend(str(r[c]) for c in cols)
    return "\n".join(parts)
