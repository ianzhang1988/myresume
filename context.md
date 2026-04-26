# CV Textual Viewer — Agent Context

## 1. Project Overview

This is a **resume display and editing tool** built with Python. It supports four modes:

- **TUI viewer** (`python main.py`) — Terminal UI built with Textual
- **Web viewer** (`python main.py --web`) — Read-only web page via Flask
- **Web editor** (`python main.py --edit`) — Full CRUD web editor via Flask
- **PDF export** (`python main.py --pdf resume.pdf`) — Generate PDF resume

**Core principle**: Data (SQLite) is completely decoupled from presentation. The resume format is fixed; different data can be loaded by editing the SQLite database.

**Tech stack**: Python 3.13, Textual, Flask, fpdf2, markdown, SQLite3

---

## 2. Directory & File Structure

```
CV/
├── cv_app/                       # Main application package
│   ├── __init__.py
│   ├── app.py                    # Textual App (main TUI entry + CSS layout)
│   ├── database.py               # SQLite schema, DAO functions, connection mgmt
│   ├── models.py                 # Dataclasses: Contact, Intro, Experience, OtherInfo
│   ├── pdf_exporter.py           # PDF generation using fpdf2 (custom Markdown renderer)
│   ├── web_editor.py             # Flask app for online editing (CRUD for all tables)
│   ├── web_viewer.py             # Flask app for read-only web display
│   ├── fonts/
│   │   ├── NotoSansSC-Regular.otf
│   │   └── NotoSansSC-Bold.otf   # PDF Chinese fonts
│   └── widgets/
│       ├── __init__.py
│       ├── clickable_table.py    # DataTable subclass: single-click opens detail
│       ├── contact_panel.py      # Part 1 top: Name + contacts
│       ├── detail_view.py        # Reusable detail pane with Back button
│       ├── experience_panel.py   # Part 2: Work experience list + detail
│       ├── intro_panel.py        # Part 1 bottom: Basic + Skills (horizontal split)
│       └── other_panel.py        # Part 3: Other info list + detail
├── cv_data/
│   └── resume.db                 # SQLite database (gitignored)
├── init_db.py                    # Initialize DB + insert sample data
├── main.py                       # CLI entry point
├── requirements.txt
├── README.md
└── context.md                    # This file
```

---

## 3. Data Model & Schema

All data lives in `cv_data/resume.db`. Four tables:

### `contact`
| Column | Type | Note |
|--------|------|------|
| id | INTEGER PK | |
| type | TEXT | e.g. "Name", "Email", "Phone", "GitHub", "访问本简历" |
| value | TEXT | The actual value |
| sort_order | INTEGER | Display order |

**Special handling**: `type == "Name"` is treated as the resume title/heading in all views. `type == "访问本简历"` is shown on a second line in TUI/Web/PDF, left-aligned with Email.

### `intro`
| Column | Type | Note |
|--------|------|------|
| id | INTEGER PK | |
| section_type | TEXT | `basic` or `skills` |
| content | TEXT | Markdown content |
| sort_order | INTEGER | |

**Display**: Both sections render side-by-side in TUI/Web. No "Basic"/"Skills" labels are shown; only the Markdown content itself.

### `experience`
| Column | Type | Note |
|--------|------|------|
| id | INTEGER PK | |
| period | TEXT | e.g. "2022.03 - 至今" |
| company | TEXT | Company name |
| summary | TEXT | Short description |
| detail_markdown | TEXT | Full detail content in Markdown |
| sort_order | INTEGER | |

### `other_info`
| Column | Type | Note |
|--------|------|------|
| id | INTEGER PK | |
| title | TEXT | Section title |
| summary | TEXT | Short description |
| detail_markdown | TEXT | Full detail content in Markdown |
| sort_order | INTEGER | |

---

## 4. CLI & Launch Modes

```bash
python main.py                    # TUI viewer (default)
python main.py --web              # Web read-only viewer (default port 8080)
python main.py --edit             # Web editor (default port 5000)
python main.py --pdf output.pdf   # Export PDF (summary only)
python main.py --pdf output.pdf --full-detail   # Export PDF with all details
python main.py --web --host 0.0.0.0 --port 9000 # Custom host/port
```

---

## 5. Module Responsibilities

### TUI (`cv_app/app.py` + widgets)
- **Layout**: Screen is `vertical` with three sections at `1fr : 2fr : 1fr`
- **Section 1**: `ContactPanel` (name + contacts) on top, `IntroPanel` below
  - `IntroPanel`: `Horizontal` split, each side contains a `Markdown` wrapped in `VerticalScroll`
- **Section 2**: `ExperiencePanel` — `ClickableDataTable` list + `ContentSwitcher` for inplace detail
- **Section 3**: `OtherPanel` — same pattern as ExperiencePanel
- **Navigation**: Click a row → `ContentSwitcher` switches to `DetailView`; Back button returns to list
- **Single-click behavior**: `ClickableDataTable._on_click` checks `event.style.meta` to ensure the click lands on a valid data row (not blank space) before opening detail

### Web Viewer (`cv_app/web_viewer.py`)
- Flask app, route `/` renders the full resume as HTML
- Contact info at top (Name as `<h1>`), then intro, experience, other info
- Click item headers to expand/collapse detail via JavaScript

### Web Editor (`cv_app/web_editor.py`)
- Flask app with routes: `/` (index), `/edit/<table>/<id>`, `/add/<table>`, `/save/<table>/<id>`, `/delete/<table>/<id>`
- Supports all four tables with auto-generated forms based on `TABLE_SCHEMAS`
- `textarea` for Markdown fields

### PDF Exporter (`cv_app/pdf_exporter.py`)
- Uses **fpdf2** with manual `multi_cell` rendering
- **Does NOT use `write_html()`** — it is unreliable for Chinese + Markdown
- Custom `draw_markdown()` parses Markdown line-by-line:
  - `# ` / `## ` / `### ` → bold headings with larger font
  - `- ` / `* ` → bullet list items with indentation
  - Plain text → normal paragraph
  - Inline formatting (`**bold**`, `` `code` ``, `[link](url)`) is stripped to plain text for reliability
- Chinese fonts: `NotoSansSC-Regular.otf` / `NotoSansSC-Bold.otf` bundled in `cv_app/fonts/`

---

## 6. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| SQLite as single source of truth | Easy to edit, backup, and swap resume data |
| `ContentSwitcher` for inplace detail | Keeps Part 1 and Part 3 visible while viewing detail |
| `ClickableDataTable` subclass | Textual's default DataTable requires Enter or double-click; we wanted single-click |
| `VerticalScroll` around Markdown | Textual's `Markdown` has `overflow-y: hidden` by default; wrapping enables scrolling |
| Manual Markdown→PDF renderer | `fpdf2.write_html()` has poor CJK support, broken list rendering, and cursor issues when mixed with `cell()` |
| OTF fonts instead of TTF | NotoSansSC CJK fonts are distributed as OTF; fpdf2 supports them directly |

---

## 7. Extension Guidelines

### Add a new resume section
1. Add table to `database.py` schema + DAO function
2. Add dataclass to `models.py`
3. Add widget in `cv_app/widgets/` (list + detail pattern)
4. Register widget in `app.py` with appropriate layout height
5. Add to `web_viewer.py` template
6. Add to `web_editor.py` `TABLE_SCHEMAS`
7. Add to `pdf_exporter.py`
8. Add sample data to `init_db.py`

### Modify contact display
- `Name` is special-cased in all three views (TUI, Web, PDF) as the main heading
- `访问本简历` is special-cased as a second line, left-aligned with Email
- Other contact types are rendered generically

### Adjust layout ratios
- Edit `app.py` CSS: `#section1 { height: 1fr; }`, `#section2 { height: 2fr; }`, `#section3 { height: 1fr; }`

---

## 8. Known Constraints & Pitfalls

- **PDF `write_html` is forbidden**: It breaks Chinese text, lists, and cursor positioning. Always use manual `multi_cell` rendering.
- **Textual `Markdown` scrolling**: Must be wrapped in `VerticalScroll` (or similar) if content may overflow.
- **DataTable click events**: Raw DataTable emits `RowSelected` only on Enter or second click. Our `ClickableDataTable` emits on valid single clicks.
- **Font files**: `cv_app/fonts/NotoSansSC-*.otf` must be present for PDF generation to work.
- **Database initialization**: After schema changes, delete `cv_data/resume.db` and run `python init_db.py`.
