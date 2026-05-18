import os
import sqlite3
from flask import Flask, render_template_string, request, redirect, url_for, flash
from .database import get_db

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "cv_data", "resume.db")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(16)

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
    .md-toolbar { display: flex; gap: 4px; margin-bottom: 6px; flex-wrap: wrap; }
    .md-toolbar button { padding: 4px 10px; border: 1px solid #ccc; background: #f8f9fa; border-radius: 4px; cursor: pointer; font-size: 13px; line-height: 1.2; }
    .md-toolbar button:hover { background: #e9ecef; border-color: #999; }
    .md-preview { border: 1px solid #ddd; border-radius: 4px; padding: 10px; min-height: 60px; background: #fafafa; margin-top: 8px; font-size: 14px; line-height: 1.5; }
    .md-preview h1 { font-size: 16px; margin: 4px 0; }
    .md-preview h2, .md-preview h3 { font-size: 14px; margin: 4px 0; }
    .md-preview ul, .md-preview ol { margin: 4px 0; padding-left: 20px; }
    .md-preview code { background: #f0f0f0; padding: 2px 4px; border-radius: 3px; font-family: Consolas, monospace; }
    .md-preview pre { background: #f4f4f4; padding: 8px; border-radius: 4px; overflow-x: auto; }
    .md-preview pre code { background: none; padding: 0; }
    .md-preview blockquote { margin: 4px 0; padding-left: 10px; border-left: 3px solid #ddd; color: #666; }
    .md-preview p { margin: 4px 0; }
    .md-preview a { color: #007bff; }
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
        <div class="md-toolbar">
          <button type="button" onclick="mdWrap('{{ col }}', '**')"><b>B</b></button>
          <button type="button" onclick="mdWrap('{{ col }}', '*')"><i>I</i></button>
          <button type="button" onclick="mdPrefix('{{ col }}', '# ')">H1</button>
          <button type="button" onclick="mdPrefix('{{ col }}', '## ')">H2</button>
          <button type="button" onclick="mdPrefix('{{ col }}', '- ')">• List</button>
          <button type="button" onclick="mdPrefix('{{ col }}', '1. ')">1. List</button>
          <button type="button" onclick="mdWrap('{{ col }}', '`')">Code</button>
          <button type="button" onclick="mdWrap('{{ col }}', '```\\n', '\\n```')">Block</button>
          <button type="button" onclick="mdPrefix('{{ col }}', '> ')">Quote</button>
          <button type="button" onclick="mdWrap('{{ col }}', '[', '](url)')">Link</button>
        </div>
        <textarea id="{{ col }}" name="{{ col }}">{{ row[col] if row else '' }}</textarea>
        <div class="md-preview" id="preview-{{ col }}"><i>Preview will appear here...</i></div>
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
  <script>
  function mdWrap(id, prefix, suffix) {
    suffix = suffix || prefix;
    var ta = document.getElementById(id);
    var s = ta.selectionStart, e = ta.selectionEnd;
    var before = ta.value.substring(0, s);
    var sel = ta.value.substring(s, e);
    var after = ta.value.substring(e);
    ta.value = before + prefix + sel + suffix + after;
    ta.focus();
    ta.selectionStart = s + prefix.length;
    ta.selectionEnd = e + prefix.length;
    updatePreview(id);
  }
  function mdPrefix(id, prefix) {
    var ta = document.getElementById(id);
    var s = ta.selectionStart;
    var val = ta.value;
    var lineStart = val.lastIndexOf('\\n', s - 1) + 1;
    var before = val.substring(0, lineStart);
    var after = val.substring(lineStart);
    ta.value = before + prefix + after;
    ta.focus();
    ta.selectionStart = ta.selectionEnd = lineStart + prefix.length;
    updatePreview(id);
  }
  function sanitizeHtml(html) {
    var allowed = /^(<\\/?)(b|i|em|strong|code|pre|blockquote|ul|ol|li|h1|h2|h3|p|br)(\\s[^>]*)?\\s*\\/?>$/i;
    var allowedLink = /^<a\\s+href="[^"]*"\\s*\\/?>$/i;
    var allowedCloseLink = /^<\\/a>$/i;
    return html.replace(/<[^>]+>/g, function(tag) {
      if (allowed.test(tag)) return tag;
      if (allowedLink.test(tag)) return tag;
      if (allowedCloseLink.test(tag)) return tag;
      return tag.replace(/</g, '&lt;').replace(/>/g, '&gt;');
    });
  }
  function updatePreview(id) {
    var el = document.getElementById('preview-' + id);
    if (!el) return;
    el.innerHTML = sanitizeHtml(mdToHtml(document.getElementById(id).value));
  }
  function mdToHtml(text) {
    if (!text) return '<i>Preview will appear here...</i>';
    var lines = text.split('\\n');
    var out = [], inUl = false, inOl = false, inCodeBlock = false, codeBlockLines = [];
    function closeLists() { if (inUl) { out.push('</ul>'); inUl = false; } if (inOl) { out.push('</ol>'); inOl = false; } }
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i], t = line.trim();
      if (t.startsWith('```')) {
        closeLists();
        if (inCodeBlock) {
          out.push('<pre><code>' + esc(codeBlockLines.join('\\n')) + '</code></pre>');
          inCodeBlock = false;
          codeBlockLines = [];
        } else {
          inCodeBlock = true;
          codeBlockLines = [];
        }
      } else if (inCodeBlock) {
        codeBlockLines.push(line);
      } else if (t.startsWith('# ')) {
        closeLists(); out.push('<h1>' + inline(t.substring(2)) + '</h1>');
      } else if (t.startsWith('## ')) {
        closeLists(); out.push('<h2>' + inline(t.substring(3)) + '</h2>');
      } else if (t.startsWith('### ')) {
        closeLists(); out.push('<h3>' + inline(t.substring(4)) + '</h3>');
      } else if (t.startsWith('> ')) {
        closeLists(); out.push('<blockquote>' + inline(t.substring(2)) + '</blockquote>');
      } else if (t.startsWith('- ')) {
        if (!inUl) { out.push('<ul>'); inUl = true; }
        out.push('<li>' + inline(t.substring(2)) + '</li>');
      } else if (/^\\d+\\. /.test(t)) {
        if (!inOl) { out.push('<ol>'); inOl = true; }
        out.push('<li>' + inline(t.replace(/^\\d+\\. /, '')) + '</li>');
      } else if (t === '') {
        closeLists(); out.push('<br>');
      } else {
        closeLists(); out.push('<p>' + inline(line) + '</p>');
      }
    }
    closeLists();
    if (inCodeBlock) {
      out.push('<pre><code>' + esc(codeBlockLines.join('\\n')) + '</code></pre>');
    }
    return out.join('');
  }
  function inline(t) {
    return t.replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>').replace(/\\*(.+?)\\*/g, '<em>$1</em>').replace(/\\[([^\\]]+)\\]\\(([^)]+)\\)/g, function(m, text, url) {
      var allowed = /^(https?:|mailto:|tel:)/i;
      return allowed.test(url) ? '<a href="' + url + '">' + text + '</a>' : '<span>[' + text + '](' + url + ')</span>';
    });
  }
  function esc(t) {
    var d = document.createElement('div'); d.textContent = t; return d.innerHTML;
  }
  document.querySelectorAll('textarea').forEach(function(ta) {
    ta.addEventListener('input', function() { updatePreview(ta.id); });
    updatePreview(ta.id);
  });
  </script>
</form>
""")


@app.route("/")
def index():
    with get_db() as db:
        data = {}
        for table_name in TABLE_SCHEMAS:
            rows = db.execute(f"SELECT * FROM {table_name} ORDER BY sort_order, id").fetchall()
            data[table_name] = [dict(r) for r in rows]
    return render_template_string(INDEX_TEMPLATE, schemas=TABLE_SCHEMAS, data=data)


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
    columns = [c for c in schema["columns"] if c != "id"]
    values = [request.form.get(c, "") for c in columns]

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
    return redirect(url_for("index"))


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


def run_editor(host="127.0.0.1", port=5000, debug=False):
    app.run(host=host, port=port, debug=debug)
