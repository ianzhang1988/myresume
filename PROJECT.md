# CV Textual Viewer — 项目总览

## 是什么

一个支持**四端输出**的简历展示与编辑工具：

| 模式 | 命令 | 说明 |
|---|---|---|
| TUI 查看器 | `python main.py` | 终端交互式浏览（Textual） |
| Web 查看器 | `python main.py --web` | 只读网页（Flask） |
| Web 编辑器 | `python main.py --edit` | 在线 CRUD 编辑（Flask） |
| PDF 导出 | `python main.py --pdf resume.pdf` | A4 PDF 生成（PyMuPDF） |
| TUI 浏览器模式 | `python main.py --tui-web` | 通过浏览器访问 TUI（textual serve） |

**核心原则**：数据（SQLite）与展示完全解耦。简历格式固定，换数据只需编辑数据库。

## 为什么

- 用一份数据源驱动 TUI / Web / PDF 三种输出
- TUI 适合快速本地浏览，Web 适合分享，PDF 适合投递
- Web Editor 让非技术人员也能维护简历内容

## 技术栈

| 层级 | 技术 |
|---|---|
| 语言 | Python 3.13 |
| TUI | Textual 8.2.4 |
| Web | Flask + Jinja2 |
| PDF | PyMuPDF (Story API) |
| Markdown | `markdown` 库 |
| 数据库 | SQLite3 |
| 开发工具 | textual-dev |

## 架构图

```
┌─────────────────────────────────────────┐
│              SQLite (resume.db)          │
│  ┌─────────┐ ┌────────┐ ┌────────────┐ │
│  │ contact │ │ intro  │ │ experience │ │
│  │ category│ │ section│ │ summary    │ │
│  │ main/link│ │ basic/ │ │ detail_md  │ │
│  └─────────┘ │ skills │ └────────────┘ │
│              └────────┘ ┌────────────┐ │
│                         │ other_info │ │
│                         └────────────┘ │
└─────────────────────────────────────────┘
                   │
    ┌──────────────┼──────────────┐
    ▼              ▼              ▼
┌────────┐  ┌──────────┐  ┌──────────┐
│  TUI   │  │   Web    │  │   PDF    │
│ Textual│  │  Flask   │  │ PyMuPDF  │
│        │  │ Viewer   │  │ Story API│
│ Detail │  │ + Editor │  │ HTML→PDF │
│ Switch │  │          │  │          │
└────────┘  └──────────┘  └──────────┘
```

## 目录结构

```
CV/
├── cv_app/
│   ├── app.py              # TUI App 入口 + CSS 布局
│   ├── database.py         # SQLite schema + DAO
│   ├── models.py           # Dataclasses
│   ├── pdf_exporter.py     # PDF 生成（HTML→Story API）
│   ├── web_editor.py       # Flask CRUD 编辑器
│   ├── web_viewer.py       # Flask 只读查看器
│   ├── templates/          # HTML 模板（Web 端）
│   │   ├── editor_index.html
│   │   ├── editor_edit.html
│   │   └── viewer.html
│   └── widgets/
│       ├── contact_panel.py
│       ├── intro_panel.py
│       ├── experience_panel.py
│       ├── other_panel.py
│       ├── detail_view.py
│       └── clickable_table.py
├── cv_data/resume.db       # SQLite 数据库（gitignored）
├── docs/                   # 过程文档归档
│   ├── CODE_REVIEW_REPORT.md
│   └── reviews/
├── tests/                  # pytest 测试套件（8 个文件，61 个用例）
├── main.py                 # CLI 入口
├── pyproject.toml          # 依赖描述（uv 管理）
└── uv.lock                 # 依赖锁定文件
```

## 快速开始

```bash
# 1. 安装依赖
uv sync

# 2. 初始化数据库
python main.py --init-db

# 3. TUI 模式
python main.py

# 4. Web 查看器
python main.py --web --port 8080

# 5. Web 编辑器
python main.py --edit --port 5000

# 6. PDF 导出
python main.py --pdf resume.pdf

# 7. TUI 浏览器模式
python main.py --tui-web --port 8000
```

## 数据库 Schema

```sql
contact(id, type, value, sort_order, category)
intro(id, section_type, content, sort_order)
experience(id, period, company, summary, detail_markdown, sort_order)
other_info(id, title, summary, detail_markdown, sort_order)
```

## License

MIT
