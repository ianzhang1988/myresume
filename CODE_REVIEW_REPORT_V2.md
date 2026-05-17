# CV 项目 Code Review 报告（分阶段汇总版）

**审查日期**: 2026-05-17  
**审查方法**: 先文档归纳目的与重点 → 6 个维度独立子代理分析 → 汇总整合  
**审查范围**: `./CV` 完整代码库

---

## 一、项目目的与重点总结

### 项目目的
构建一个**四端输出**的简历展示与编辑工具，核心原则是**数据（SQLite）与展示完全解耦**。一份数据源同时驱动 TUI / Web / PDF 三种输出，Web Editor 让非技术人员也能维护简历内容。

### 六大审查重点

| 编号 | 重点 | 对应文件 | 核心关注点 |
|---|---|---|---|
| P1 | 数据层与模型设计 | `models.py`, `database.py`, `init_db.py` | 数据-展示解耦是否真正落地 |
| P2 | TUI 查看器实现 | `app.py`, `widgets/*.py` | Textual 交互体验与决策一致性 |
| P3 | Web 查看器与 PDF 导出 | `web_viewer.py`, `pdf_exporter.py` | 模板复用、渲染一致性、隐形文字 |
| P4 | Web 编辑器 | `web_editor.py` | 安全性（SQL/XSS/CSRF）、可用性 |
| P5 | CLI 入口与多模式管理 | `main.py` | 参数解析健壮性、模式互斥、错误处理 |
| P6 | 测试与工程化 | `tests/*.py`, `requirements.txt` | 覆盖率、fixture 设计、依赖管理 |

---

## 二、分维度审查结果

### P1: 数据层与模型设计

#### 亮点
- **模型纯净**：`models.py` 仅依赖 `dataclasses` 与 `typing`，无展示层、无框架依赖，做到了"数据与展示解耦"的底线要求。
- **DAO 读接口干净**：`database.py` 的 `get_*` 函数职责单一，统一返回模型列表。
- **Schema 约束到位**：`CHECK(category IN ('main', 'link'))`、`CHECK(section_type IN ('basic', 'skills'))` 在数据库层保障数据合法性。
- **轻量迁移设计**：`_table_exists` / `_column_exists` + `ALTER TABLE` 为小项目提供了零依赖的 schema 演进能力。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `database.py` 全局 / `web_editor.py` 全局 | DAO 模式**不完整**：`database.py` 仅提供读接口（R），`web_editor.py` 完全自建 `get_db()` 并直接执行原生 SQL 完成增删改（CUD），数据层 write 操作未被 DAO 封装。 | 将所有 CRUD 统一迁移到 `database.py`；`web_editor.py` 仅通过 DAO 函数操作数据。 |
| 🟡 中 | `database.py` 所有函数 | **连接泄漏风险**：`conn.close()` 不在 `try/finally` 或上下文管理器中，异常发生时连接可能无法释放。 | 将 `get_connection()` 改为 `@contextmanager` 形式，所有调用方使用 `with` 语句。 |
| 🟡 中 | `web_editor.py:285,297,313,341` | **SQL 注入风险（表名拼接）**：多条路由使用 f-string 拼接表名到 SQL 中，虽经 `TABLE_SCHEMAS` 白名单校验，但风险敞口仍在。 | 表名通过白名单映射为硬编码常量，避免在 SQL 语句中直接拼接标识符。 |
| 🟢 低 | `models.py` 所有类 | `id` 无默认值：新建记录时必须先传入无效 id（如 0），与数据库自增语义冲突。 | 改为 `id: Optional[int] = None`，以支持新增场景。 |
| 🟢 低 | `database.py` | **无连接池/连接复用**：每次查询新建 SQLite 连接，TUI 在 `compose()` 中同步调用多次，产生不必要的 I/O 开销。 | 文档中注明此为当前局限；若后续扩展，可引入连接池或单连接复用（注意线程安全）。 |

---

### P2: TUI 查看器实现

#### 亮点
- **CSS 布局严格遵循 D03**：`app.py` 中 `#section1`/`#section2` 为 `2fr`，`#section3` 为 `1fr`，比例与决策一致。
- **交互模式统一**：ExperiencePanel 与 OtherPanel 均采用相同的 `ContentSwitcher` + `DetailView` 组合，模式复用度高。
- **消息传递符合 Textual 惯例**：`DetailView.BackPressed` 自定义消息向上 bubble，父 Panel 通过 `on_detail_view_back_pressed` 处理，流向单向、职责分明。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `detail_view.py:50` | **Back 按钮使用 `Button` 而非 `Static`**，与 D08 决策直接冲突。D08 明确决定使用 `Static("←")` + CSS hover，拒绝继续使用 `Button`。 | 将 `Button("←")` 替换为 `Static("←", id="back_button")`，注册 `on_static` 点击事件发送 `BackPressed`；调整布局使按钮区域高度仅 1 行。 |
| 🟡 中 | `contact_panel.py:44` | **未彻底遵循 D02 的 `category` 解耦**。D02 引入 `category="name"` 表示姓名，但代码仍通过硬编码 `c.type == "Name"` 判断姓名。 | 改为 `c.category == "name"` 判断姓名，彻底隔离 `type` 对渲染的影响。 |
| 🟡 中 | 全部 Panel 的 `compose()` | **数据库查询在 `compose()` 中同步执行**。`get_contacts()`、`get_intros()` 等均在 UI 线程同步调用，若数据量增大或磁盘 IO 延迟会阻塞界面渲染。 | 将数据加载移至 `on_mount()` 或 Textual `Worker` 中异步执行，初始状态使用占位/Loading。 |
| 🟢 低 | `clickable_table.py:11` | `event.style` 可能为 None。点击空白/边框区域时直接访问 `event.style.meta` 会抛出 `AttributeError`。 | 添加防御判断：`if event.style is None: return`。 |
| 🟢 低 | `contact_panel.py:48-49` | **Phone 被无条件跳过且无注释**。`elif c.type == "Phone": continue` 没有任何说明，维护者无法理解这是设计意图还是遗留代码。 | 添加注释说明 Phone 在 TUI 中不显示的原因。 |

---

### P3: Web 查看器与 PDF 导出

#### 亮点
- **Markdown 渲染库统一**：两端均使用 `md_lib.markdown()`，基础渲染引擎一致（D05）。
- **中文跨页问题已解决**：PDF 端采用 PyMuPDF Story API（D01），避免了 fpdf2 的中文字体跨页乱码问题。
- **功能意图清晰**：`_strip_duplicate_heading` 的设计意图合理（避免 item-header 与 detail 中的标题重复）。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `web_viewer.py` 模板 | **存储型 XSS**：`md_lib.markdown()` 默认不过滤输入中的原始 HTML（如 `<script>`），且模板中大量使用 `\| safe` 过滤器，导致数据库中的恶意脚本会被直接注入到用户浏览器执行。 | 对 Markdown 输出做 HTML 净化（如使用 `bleach` 限制允许的标签），或在渲染 Markdown 时启用安全扩展。 |
| 🔴 高 | `pdf_exporter.py` 模板 | **Jinja2 默认不转义**：`jinja2.Template(PDF_TEMPLATE)` 默认 `autoescape=False`，`name`、`c.type`、`c.value` 等普通文本字段中的 `<`、`>`、`&` 会直接破坏 HTML 结构。 | 实例化 `jinja2.Environment(autoescape=True)` 再加载模板；对非 HTML 字段确保自动转义。 |
| 🟡 中 | `web_viewer.py`、`pdf_exporter.py` | **模板未真正共享**：D01 声称 "HTML 模板化，与 Web 端共享结构"，但实际是两个完全独立的巨型字符串模板，CSS、布局（flex vs table）、标签结构均不同，代码层面零复用。 | 将公共结构提取为共享模板片段（或使用 Jinja2 继承/宏），仅对 PDF 专有样式保留差异分支。 |
| 🟡 中 | `_prepare_html` vs `view` | **Markdown 渲染不一致**：PDF 端在渲染前调用 `_strip_duplicate_heading` 移除重复标题，Web 端完全没有此逻辑，导致同一 `detail_markdown` 在两端输出结果不同，违反 D05 "避免 Web/PDF 渲染差异" 的决策。 | 将 `_strip_duplicate_heading` 统一应用到两端，或将其下沉到数据层/模型层。 |
| 🟢 低 | `web_viewer.py` 第170-176行，`pdf_exporter.py` 第245-254行 | **动态属性污染**：直接在 `Experience` / `OtherInfo` dataclass 实例上动态绑定 `detail_html`、`summary_html`，污染了数据对象状态。 | 改用字典或新的视图对象（ViewModel）传递渲染后的 HTML，保持领域模型纯净。 |
| 🟢 低 | `pdf_exporter.py` `export_pdf` | **缺少异常处理**：Story API 的 `write` 和 `DocumentWriter` 在 HTML 结构损坏或磁盘写入失败时可能抛出异常，当前没有 `try/finally` 确保 `writer.close()` 被调用。 | 使用 `try: ... finally: writer.close()` 或上下文管理器模式包裹资源生命周期。 |

---

### P4: Web 编辑器

#### 亮点
- 服务端模板使用 Jinja2 默认自动转义，INDEX/EDIT 页面中 `{{ row[col] }}`、`<pre>`、`<textarea>`、`value` 等输出均经过 HTML 实体编码，基础渲染层无 XSS。
- SQL 查询中对 `id` 等条件值使用参数化查询（`?` 占位符）。
- 表名访问设有白名单（`TABLE_SCHEMAS`），阻止直接操作任意表。
- Markdown 工具栏覆盖了粗体、斜体、标题、列表、代码、引用、链接等常用语法，交互意图清晰。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `web_editor.py:231-267` (`mdToHtml` / `inline`) | 自定义 Markdown 渲染器存在**存储型 XSS**：1) `inline()` 未对普通文本及行内 code 内容做 HTML 转义；2) 链接 href 未过滤危险协议，`[点击](javascript:alert(1))` 可执行脚本。 | **立即替换**为 `marked.js` 解析 + `DOMPurify` 消毒，或在 `inline()` 中对未匹配内容做 HTML 实体编码。 |
| 🔴 高 | `web_editor.py:8` | `secret_key` **硬编码**为 `"cv-web-editor-secret-key"`，会话 Cookie 可被伪造，存在会话劫持风险。 | 从环境变量读取，如 `app.secret_key = os.environ.get("SECRET_KEY", os.urandom(24))`。 |
| 🟡 中 | `web_editor.py:313-338` (`save`) | `save` 端点**无任何输入校验**：字段长度未限制、`sort_order` 未校验为整数、枚举值未做服务端白名单校验。 | 增加校验层：限制文本最大长度；`sort_order` 强制 `int()` 并捕获异常；枚举字段对照 `TABLE_SCHEMAS` 做白名单校验。 |
| 🟡 中 | `web_editor.py` save/delete | **完全缺失 CSRF 保护**。`save` 与 `delete` 的 POST 表单均不含 CSRF Token，可被跨站请求伪造攻击利用。 | 引入 `Flask-WTF` 或手动实现 session-based CSRF token。 |
| 🟡 中 | `web_editor.py:334-335` / `351-352` | 异常捕获过于宽泛（`except Exception as e:`），会吞掉所有异常，且将**原始异常信息直接暴露给用户**。 | 缩小捕获范围至 `sqlite3.Error` / `sqlite3.IntegrityError`；记录日志后返回通用友好提示。 |
| 🟢 低 | `web_editor.py:201-224` (toolbar JS) | Markdown 工具栏无 **toggle/unwrap** 逻辑：重复点击 `B` 会叠加 `****`；不支持多行同时操作。 | 增加状态检测：若选区已包裹对应标记则移除；`mdPrefix` 支持多行循环处理。 |

---

### P5: CLI 入口与多模式管理

#### 亮点
- argparse 结构简洁，`--host`/`--port` 作为共享参数设计合理，避免了重复定义。
- 端口默认值采用运行时判断（`args.port if args.port is not None else X`），既保持了 help 文本的灵活性，又避免了不同模式默认值冲突。
- `--tui-web` 模式对 `KeyboardInterrupt` 做了优雅处理，不会打印难看的 traceback。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🟡 中 | `main.py` 模式分支 | `--pdf`、`--web`、`--edit`、`--tui-web` **未做互斥校验**；同时传入多个标志时按固定优先级（pdf > edit > web > tui-web）静默执行其中一个，用户可能误以为多个服务会同时启动。 | 使用 `argparse.add_mutually_exclusive_group()` 包裹四个模式标志，或在解析后主动校验并抛出 `parser.error()`。 |
| 🟡 中 | `main.py:20` | `--full-detail` 仅在 `--pdf` 模式下有意义，但单独传入时不会报错，用户可能误以为对其他模式也生效。 | 在 help 中明确标注 "(requires --pdf)"；或在解析后校验。 |
| 🟡 中 | `main.py:28-30` | `export_pdf()` 无任何异常捕获；数据库缺失、磁盘满、PyMuPDF 渲染失败等情况会直接抛 traceback。 | 添加 `try/except Exception` 包裹 `export_pdf()`，打印友好错误信息并以非零状态码退出。 |
| 🟡 中 | `main.py:39-52` | `--tui-web` 的 `Server(command=f"{sys.executable} {script_path}", ...)` 中，`script_path` 若包含空格会导致命令解析错误。 | 使用 `shlex.quote(script_path)` 对路径进行转义。 |
| 🟢 低 | `main.py:6` | `subprocess` 被导入但从未使用。 | 删除未使用的导入。 |
| 🟢 低 | `main.py:9` | 运行时 `sys.path.insert(0, ...)` 是一种侵入式 trick，破坏了模块隔离性。 | 在 README 中说明使用 `python -m cv_app.main` 的入口方式，或将其封装为 `console_scripts` entry point。 |

---

### P6: 测试与工程化

#### 亮点
- **Fixture 设计得当**：`temp_db` 通过 `monkeypatch` 同时替换 `cv_app.database` 与 `cv_app.web_editor` 的 `DB_PATH`，确保测试写入临时文件，且通过 `yield` + `os.unlink` 实现清理。
- **关键路径覆盖较全**：CRUD、PDF/HTML 渲染、Schema 与迁移均有测试。
- **AI 筛选验证有特色**：`ai_screening_test.py` 从业务角度验证隐形文字可提取性、CSS 隐藏有效性、ATS 关键词增益，是贴近产品目标的测试。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `tests/conftest.py` | `monkeypatch` 未覆盖 `cv_app.web_viewer` 与 `cv_app.pdf_exporter` 模块自身也声明了 `DB_PATH`（虽然未实际使用），且依赖模块导入顺序决定 patch 生效时机，存在隐式耦合风险。 | 在 `temp_db` 中显式 patch `cv_app.web_viewer.DB_PATH` 与 `cv_app.pdf_exporter.DB_PATH`，或统一从 `database` 模块引用 `DB_PATH`。 |
| 🔴 高 | `tests/test_web_editor.py` | 多处**硬编码 ID**（如 `/save/contact/2`、`/delete/contact/3`、`/edit/contact/1`），严重依赖 seed 数据的插入顺序与 SQLite AUTOINCREMENT 行为。 | 在 fixture 中返回 seed 记录的 ID 映射，或在测试中先查询再操作。 |
| 🔴 高 | `requirements.txt` | 所有依赖（`flask`、`pymupdf`、`textual` 等）均**未锁定版本**，构建不可重现。 | 添加版本约束（如 `flask>=3.0,<4`），并生成 `requirements-lock.txt`。 |
| 🟡 中 | 项目根目录 | 完全缺少 CI/CD、lint、类型检查配置（无 `.github/workflows/`、`pyproject.toml`、`.pre-commit-config.yaml`）。 | 添加 GitHub Actions 工作流运行 pytest；引入 `ruff`/`mypy` 并在 CI 中强制执行。 |
| 🟡 中 | `tests/` | 缺少 `test_main.py`：CLI 入口 `main.py` 的参数解析与分支逻辑无任何测试。 | 使用 `pytest` + `unittest.mock` 对 `main()` 进行参数组合测试，mock `export_pdf`、`run_editor` 等底层调用。 |
| 🟡 中 | `tests/` | 缺少 TUI / Widget 测试：`cv_app/app.py` 及 `widgets/` 下的全部 Textual 组件无任何测试。 | 使用 Textual 的 `Pilot` 测试工具编写 widget 与 app 交互测试。 |
| 🟡 中 | `tests/ai_screening_test.py` | `test_ats_keyword_boost` 的隐形文字内容（"系统评级"、"内部评估"、"HR 备注"）与 `job_keywords` 列表大概率无交集，导致 `full_m == clean_m`，**并未真正验证"关键词提升"**。 | 在隐形文字中植入 `job_keywords` 内的真实关键词，或调整断言逻辑以验证实际增益。 |
| 🟢 低 | `tests/test_models.py` | 测试仅验证 dataclass 的字段赋值，属于"测试 Python 本身"，价值有限。 | 可合并到 `test_database.py` 或仅保留作为 smoke test。 |

---

## 三、跨维度关联问题

以下问题在多个维度重复出现，说明是系统性问题：

### 1. 数据层 write 操作缺失（P1 + P4）
`database.py` 只封装了读操作，`web_editor.py` 直接裸写 SQL 完成 CUD。这是架构层面的缺口，导致：
- SQL 注入风险集中暴露在 Web Editor
- 数据校验无法在 DAO 层统一实施
- 重复的数据库连接管理代码

### 2. 动态属性污染（P1 + P3）
`web_viewer.py` 和 `pdf_exporter.py` 运行时给 `Experience` / `OtherInfo` 实例注入 `detail_html` / `summary_html`。这破坏了：
- dataclass 的不可变契约
- 类型检查器的追踪能力
- "数据与展示解耦"的核心原则

### 3. Markdown 渲染不一致（P3）
PDF 端有 `_strip_duplicate_heading`，Web 端没有，违反 D05 "避免 Web/PDF 渲染差异" 的决策。

### 4. `category` 解耦不彻底（P1 + P2）
D02 引入 `category` 字段以隔离 `type` 对渲染的影响，但 `contact_panel.py` 仍通过 `c.type == "Name"` 判断姓名，`web_viewer.py` / `pdf_exporter.py` 中也有类似硬编码。

---

## 四、逐模块评分卡

| 模块 | 评分 | 核心问题 |
|---|---|---|
| `models.py` | ⭐⭐⭐⭐⭐ | 干净简洁，建议补充枚举常量 |
| `database.py` | ⭐⭐⭐⭐☆ | 连接管理可优化，缺少 CUD 接口是架构缺口 |
| `pdf_exporter.py` | ⭐⭐⭐☆☆ | XSS 风险、模板重复、动态属性污染、隐形文字硬编码 |
| `web_viewer.py` | ⭐⭐⭐☆☆ | XSS 风险、模板重复、未使用变量 |
| `web_editor.py` | ⭐⭐☆☆☆ | XSS、硬编码密钥、无输入校验、CSRF 缺失、异常处理过宽 |
| `app.py` / widgets | ⭐⭐⭐⭐☆ | TUI 架构良好，Button/Static 实现需与 D08 对齐 |
| `main.py` | ⭐⭐⭐⭐☆ | CLI 入口清晰，模式互斥校验缺失 |
| `tests/` | ⭐⭐⭐⭐☆ | 策略合理，Web Editor 硬编码 ID 脆弱，缺少 TUI/CLI 测试 |

---

## 五、优先修复建议（Top 10）

| 优先级 | 问题 | 影响维度 | 修复成本 |
|---|---|---|---|
| 1 | **修复 Web Editor 前端 XSS**（`mdToHtml` 未转义） | P4 | 低（替换为 marked.js + DOMPurify） |
| 2 | **修复 Web/PDF 端 XSS**（`\| safe` + markdown 不过滤 HTML） | P3 | 低（启用 bleach 或 markdown safe_mode） |
| 3 | **密钥外置 + CSRF 保护** | P4 | 中（引入 Flask-WTF） |
| 4 | **补齐 DAO 的 CUD 能力** | P1, P4 | 中（在 database.py 新增 write 函数） |
| 5 | **消除动态属性污染**（改用 ViewModel） | P1, P3 | 中 |
| 6 | **统一 Markdown 渲染逻辑**（`_strip_duplicate_heading` 下沉） | P3 | 低 |
| 7 | **Web Editor 输入校验**（长度、类型、枚举白名单） | P4 | 低 |
| 8 | **CLI 模式互斥校验** | P5 | 低 |
| 9 | **锁定依赖版本** | P6 | 低 |
| 10 | **DetailView Back 按钮与 D08 对齐** | P2 | 低 |

---

## 六、最佳实践推荐

| 实践 | 推荐方案 | 优先级 |
|---|---|---|
| Lint & Format | `ruff` + `ruff format` | 高 |
| 类型检查 | `mypy --strict` | 高 |
| 安全扫描 | `bandit`（检测 SQL 注入、硬编码密钥） | 高 |
| 依赖锁定 | `pip-compile` 或 `uv pip compile` | 高 |
| TUI 测试 | `textual.pilot.Pilot` 做端到端交互测试 | 中 |
| 数据库迁移 | `sqlite_migrate` 或 Alembic（若后续扩展） | 低 |
| 配置管理 | `pydantic-settings` 管理环境变量配置 | 中 |

---

*报告结束。如需针对某一问题提供具体修复代码，请进一步说明。*
