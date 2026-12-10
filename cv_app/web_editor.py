import os
import sqlite3
import markdown as md_lib
from flask import Flask, render_template_string, request, redirect, url_for, flash
from .database import get_db, register_teardown
from .database import VARIANT_TABLES as _VARIANT_TABLES
from . import variants as variants_service

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(16)
register_teardown(app)  # 请求级连接：get_db 的 g.db 在请求结束统一关闭

TABLE_SCHEMAS = {
    "contact": {
        "columns": ["id", "type", "value", "sort_order", "category"],
        "labels": ["ID", "类型", "值", "排序", "展示方式"],
        "types": {"id": "hidden", "type": "text", "value": "text", "sort_order": "number", "category": "select"},
        "options": {"category": ["main", "link"]},
    },
    "intro": {
        "columns": ["id", "section_type", "content", "sort_order"],
        "labels": ["ID", "类型", "内容(Markdown)", "排序"],
        "types": {"id": "hidden", "section_type": "select", "content": "textarea", "sort_order": "number"},
        "options": {"section_type": ["basic", "skills"]},
        "hints": {
            "content": {
                "basic": "1-2 句自信断言式自我评价，避免「吃苦耐劳」式空话；年限等硬条件显式写出（如「5 年以上后端经验」）。写法清单见页头「写作指导」",
                "skills": "用 JD 原词（JD 写 Kubernetes 就别只写 K8s）；全称+缩写双写（如「大型语言模型（LLM）」）；技能清单是机器抽取权重最高的区块",
            },
        },
    },
    "experience": {
        "columns": ["id", "period", "company", "summary", "detail_markdown", "sort_order"],
        "labels": ["ID", "时间", "公司", "简述", "详细内容(Markdown)", "排序"],
        "types": {
            "id": "hidden",
            "period": "text",
            "company": "text",
            "summary": "textarea",
            "detail_markdown": "textarea",
            "sort_order": "number",
        },
        "hints": {
            "summary": "量化成果（「P99 延迟降低 40%」优于「优化了性能」）；技术栈写进成果句（「用 Go 重构订单服务，QPS 提升 3 倍」）；动词开头、结果收尾",
            "detail_markdown": "同简述的写法：量化成果优先，可按「主要职责 / 技术亮点」分段",
        },
    },
    "other_info": {
        "columns": ["id", "title", "summary", "detail_markdown", "sort_order"],
        "labels": ["ID", "标题", "简述", "详细内容(Markdown)", "排序"],
        "types": {
            "id": "hidden",
            "title": "text",
            "summary": "textarea",
            "detail_markdown": "textarea",
            "sort_order": "number",
        },
        "hints": {
            "summary": "参考工作经历的写法；开源/博客等给出可验证数据（Star 数、阅读量）",
            "detail_markdown": "给出可验证数据（Star 数、阅读量、链接），避免空泛描述",
        },
    },
}

_TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


def _load_template(name: str) -> str:
    with open(os.path.join(_TEMPLATE_DIR, name), encoding="utf-8") as f:
        return f.read()


@app.route("/")
def index():
    with get_db() as db:
        data = {}
        for table_name in TABLE_SCHEMAS:
            # 主页只展示 master 行；变体行由 /variants 系列页面管理
            if table_name in _VARIANT_TABLES:
                rows = db.execute(
                    f"SELECT * FROM {table_name} WHERE variant_id IS NULL ORDER BY sort_order, id"
                ).fetchall()
            else:
                rows = db.execute(f"SELECT * FROM {table_name} ORDER BY sort_order, id").fetchall()
            data[table_name] = [dict(r) for r in rows]
    return render_template_string(_load_template("editor_index.html"), schemas=TABLE_SCHEMAS, data=data)


@app.route("/edit/<table>/<int:id>")
def edit(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    with get_db() as db:
        row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
    if not row:
        flash("记录不存在", "error")
        return redirect(url_for("index"))
    return render_template_string(
        _load_template("editor_edit.html"),
        table=table, schema=TABLE_SCHEMAS[table], row=dict(row),
        next=request.args.get("next", ""),
    )


def _safe_next(default_endpoint="index"):
    """保存后跳转目标：只接受本地路径（/ 开头且非 //），防 open redirect。"""
    nxt = request.form.get("next", "")
    if nxt.startswith("/") and not nxt.startswith("//"):
        return redirect(nxt)
    return redirect(url_for(default_endpoint))


@app.route("/add/<table>")
def add(table):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    return render_template_string(
        _load_template("editor_edit.html"),
        table=table, schema=TABLE_SCHEMAS[table], row=None,
        next=request.args.get("next", ""),
    )


@app.route("/save/<table>/<int:id>", methods=["POST"])
def save(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))

    schema = TABLE_SCHEMAS[table]
    columns = [c for c in schema["columns"] if c != "id"]
    values = []
    for c in columns:
        v = request.form.get(c, "")
        if schema["types"].get(c) == "number":
            # number 列不能直接存空串（SQLite 会以 TEXT 存进 INTEGER 列）
            if not v.strip():
                v = 0
            else:
                try:
                    v = int(v)
                except ValueError:
                    flash(f"保存失败: {c} 必须是整数", "error")
                    return redirect(url_for("index"))
        values.append(v)

    with get_db() as db:
        try:
            if id == 0:
                placeholders = ", ".join(["?"] * len(columns))
                db.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values)
                flash("新增成功", "success")
            else:
                sets = ", ".join([f"{c} = ?" for c in columns])
                db.execute(f"UPDATE {table} SET {sets} WHERE id = ?", values + [id])
                flash("保存成功", "success")
            db.commit()
        except sqlite3.Error as e:
            flash(f"保存失败: {e}", "error")
    return _safe_next()


@app.route("/delete/<table>/<int:id>", methods=["POST"])
def delete(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    with get_db() as db:
        try:
            db.execute(f"DELETE FROM {table} WHERE id = ?", (id,))
            db.commit()
            flash("删除成功", "success")
        except sqlite3.Error as e:
            flash(f"删除失败: {e}", "error")
    return redirect(url_for("index"))


_GUIDE_PATH = os.path.join(os.path.dirname(__file__), "..", "docs", "ai-screening-guide.md")


@app.route("/guide")
def guide():
    """写作指导：渲染 docs/ai-screening-guide.md（单一出处，不在此处复护内容）。"""
    with open(_GUIDE_PATH, encoding="utf-8") as f:
        content = md_lib.markdown(f.read(), extensions=["tables", "fenced_code"])
    return render_template_string(_load_template("editor_guide.html"), content=content)


# ---------- 变体审查面（全部为 cv_app.variants 服务层薄壳） ----------

@app.route("/variants")
def variants_index():
    return render_template_string(
        _load_template("editor_variants.html"),
        variants=variants_service.list_variants(),
    )


@app.route("/variants/<int:variant_id>/diff")
def variant_diff(variant_id):
    try:
        variant = variants_service.get_variant(variant_id)
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("variants_index"))
    diff = variants_service.get_diff(variant_id)
    return render_template_string(
        _load_template("editor_variant_diff.html"),
        variant=variant, diff=diff,
        next_path=url_for("variant_diff", variant_id=variant_id),
    )


@app.route("/variants/<int:variant_id>/delete", methods=["POST"])
def variant_delete(variant_id):
    try:
        variants_service.delete_variant(variant_id)
        flash("变体已删除", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("variants_index"))


def run_editor(host="127.0.0.1", port=5000, debug=False):
    app.run(host=host, port=port, debug=debug)