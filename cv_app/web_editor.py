import os
import sqlite3
from flask import Flask, render_template_string, request, redirect, url_for, flash

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "cv_data", "resume.db")

app = Flask(__name__)
app.secret_key = "cv-web-editor-secret-key"

TABLE_SCHEMAS = {
    "contact": {
        "columns": ["id", "type", "value", "sort_order", "category"],
        "labels": ["ID", "类型", "值", "排序", "展示方式(main/link)"],
        "types": {"id": "hidden", "type": "text", "value": "text", "sort_order": "number", "category": "text"},
    },
    "intro": {
        "columns": ["id", "section_type", "content", "sort_order"],
        "labels": ["ID", "类型(basic/skills)", "内容(Markdown)", "排序"],
        "types": {"id": "hidden", "section_type": "text", "content": "textarea", "sort_order": "number"},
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
    },
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


HTML_HEAD = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CV Editor</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; color: #333; }
    .container { max-width: 1200px; margin: 0 auto; background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
    h1 { margin-top: 0; font-size: 24px; border-bottom: 2px solid #333; padding-bottom: 10px; }
    h2 { font-size: 20px; margin-top: 30px; color: #222; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; vertical-align: top; }
    th { background: #f0f0f0; font-weight: 600; }
    tr:nth-child(even) { background: #fafafa; }
    td pre, td textarea { white-space: pre-wrap; word-break: break-word; margin: 0; font-family: inherit; }
    .btn { display: inline-block; padding: 6px 12px; margin-right: 5px; border: none; border-radius: 4px; cursor: pointer; text-decoration: none; font-size: 13px; }
    .btn-primary { background: #007bff; color: #fff; }
    .btn-danger { background: #dc3545; color: #fff; }
    .btn-success { background: #28a745; color: #fff; }
    .btn:hover { opacity: 0.9; }
    .actions { margin-top: 10px; }
    label { display: block; margin-top: 15px; font-weight: 600; }
    input[type="text"], input[type="number"], textarea { width: 100%; padding: 8px; margin-top: 5px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; font-family: inherit; font-size: 14px; }
    textarea { min-height: 120px; resize: vertical; }
    .form-actions { margin-top: 20px; }
    .flash { padding: 10px 15px; margin-bottom: 15px; border-radius: 4px; }
    .flash.success { background: #d4edda; color: #155724; }
    .flash.error { background: #f8d7da; color: #721c24; }
    .nav { margin-bottom: 20px; }
    .nav a { color: #007bff; text-decoration: none; }
  </style>
</head>
<body>
  <div class="container">
    <h1>📝 简历在线编辑器</h1>
    <div class="nav"><a href="{{ url_for('index') }}">← 返回首页</a></div>
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% if messages %}
        {% for category, message in messages %}
          <div class="flash {{ category }}">{{ message }}</div>
        {% endfor %}
      {% endif %}
    {% endwith %}
"""

HTML_TAIL = """
  </div>
</body>
</html>
"""


def wrap_html(content: str) -> str:
    return HTML_HEAD + content + HTML_TAIL


INDEX_TEMPLATE = wrap_html("""
{% for table_name, schema in schemas.items() %}
  <h2>{{ table_name }}</h2>
  <table>
    <thead>
      <tr>
        {% for label in schema.labels %}
          <th>{{ label }}</th>
        {% endfor %}
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      {% for row in data[table_name] %}
      <tr>
        {% for col in schema.columns %}
          <td>
            {% if schema.types[col] == 'textarea' %}
              <pre>{{ row[col] }}</pre>
            {% else %}
              {{ row[col] }}
            {% endif %}
          </td>
        {% endfor %}
        <td>
          <a class="btn btn-primary" href="{{ url_for('edit', table=table_name, id=row['id']) }}">编辑</a>
          <form style="display:inline" method="post" action="{{ url_for('delete', table=table_name, id=row['id']) }}" onsubmit="return confirm('确定删除吗？');">
            <button type="submit" class="btn btn-danger">删除</button>
          </form>
        </td>
      </tr>
      {% endfor %}
    </tbody>
  </table>
  <div class="actions">
    <a class="btn btn-success" href="{{ url_for('add', table=table_name) }}">+ 新增 {{ table_name }}</a>
  </div>
{% endfor %}
""")

EDIT_TEMPLATE = wrap_html("""
<h2>{{ '编辑' if row else '新增' }} {{ table }}</h2>
<form method="post" action="{{ url_for('save', table=table, id=row['id'] if row else 0) }}">
  {% for col in schema.columns %}
    {% if col == 'id' and not row %}
      <input type="hidden" name="id" value="">
    {% elif col == 'id' %}
      <input type="hidden" name="id" value="{{ row[col] }}">
    {% else %}
      <label for="{{ col }}">{{ schema.labels[loop.index0] }}</label>
      {% if schema.types[col] == 'textarea' %}
        <textarea id="{{ col }}" name="{{ col }}">{{ row[col] if row else '' }}</textarea>
      {% elif schema.types[col] == 'number' %}
        <input type="number" id="{{ col }}" name="{{ col }}" value="{{ row[col] if row else 0 }}">
      {% else %}
        <input type="text" id="{{ col }}" name="{{ col }}" value="{{ row[col] if row else '' }}">
      {% endif %}
    {% endif %}
  {% endfor %}
  <div class="form-actions">
    <button type="submit" class="btn btn-success">保存</button>
    <a class="btn" href="{{ url_for('index') }}" style="background:#6c757d;color:#fff;">取消</a>
  </div>
</form>
""")


@app.route("/")
def index():
    db = get_db()
    data = {}
    for table_name in TABLE_SCHEMAS:
        rows = db.execute(f"SELECT * FROM {table_name} ORDER BY sort_order, id").fetchall()
        data[table_name] = [dict(r) for r in rows]
    db.close()
    return render_template_string(INDEX_TEMPLATE, schemas=TABLE_SCHEMAS, data=data)


@app.route("/edit/<table>/<int:id>")
def edit(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    db = get_db()
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
    db.close()
    if not row:
        flash("记录不存在", "error")
        return redirect(url_for("index"))
    return render_template_string(EDIT_TEMPLATE, table=table, schema=TABLE_SCHEMAS[table], row=dict(row))


@app.route("/add/<table>")
def add(table):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    return render_template_string(EDIT_TEMPLATE, table=table, schema=TABLE_SCHEMAS[table], row=None)


@app.route("/save/<table>/<int:id>", methods=["POST"])
def save(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))

    schema = TABLE_SCHEMAS[table]
    db = get_db()
    columns = [c for c in schema["columns"] if c != "id"]
    values = [request.form.get(c, "") for c in columns]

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
    except Exception as e:
        flash(f"保存失败: {e}", "error")
    finally:
        db.close()
    return redirect(url_for("index"))


@app.route("/delete/<table>/<int:id>", methods=["POST"])
def delete(table, id):
    if table not in TABLE_SCHEMAS:
        flash(f"未知表: {table}", "error")
        return redirect(url_for("index"))
    db = get_db()
    try:
        db.execute(f"DELETE FROM {table} WHERE id = ?", (id,))
        db.commit()
        flash("删除成功", "success")
    except Exception as e:
        flash(f"删除失败: {e}", "error")
    finally:
        db.close()
    return redirect(url_for("index"))


def run_editor(host="127.0.0.1", port=5000, debug=False):
    app.run(host=host, port=port, debug=debug)
