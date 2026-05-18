# CV 项目 Code Review 报告（最终汇总版）

**审查日期**: 2026-05-17  
**审查方法**: 6 个维度独立子代理分析 → 结果写入本地文件 → 主代理基于本地文件汇总  
**审查范围**: `./CV` 完整代码库

**分维度报告文件**:
- `reviews/review_p1_data_layer.md` — 数据层与模型设计
- `reviews/review_p2_tui_viewer.md` — TUI 查看器实现
- `reviews/review_p3_web_pdf.md` — Web 查看器与 PDF 导出
- `reviews/review_p4_web_editor.md` — Web 编辑器
- `reviews/review_p5_cli.md` — CLI 入口与多模式管理
- `reviews/review_p6_tests.md` — 测试与工程化

---

## 一、项目目的与重点

构建一个**四端输出**的简历展示与编辑工具，核心原则是**数据（SQLite）与展示完全解耦**。一份数据源同时驱动 TUI / Web / PDF 三种输出，Web Editor 让非技术人员也能维护简历内容。

---

## 二、分维度审查结果（基于本地文件如实汇总）

### P1: 数据层与模型设计

#### 亮点
- **模型定义纯粹、无展示层耦合**。`models.py` 仅包含 4 个 dataclass，没有导入任何 Web 框架或 TUI 组件。
- **Schema 约束完整**。`CHECK(category IN ('main', 'link'))`、`CHECK(section_type IN ('basic', 'skills'))` 在数据库层面保证了数据合法性。
- **Seed 脚本职责单一**。`init_db.py` 只负责建表与灌入示例数据，不对业务代码产生副作用。
- **排序字段统一**。所有表均包含 `sort_order INTEGER NOT NULL DEFAULT 0`。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🟡 中 | `database.py:10-12` | `get_connection()` 无连接池，每次调用创建全新连接 | 单线程场景下开销低可接受；若未来并发增加，引入连接复用 |
| 🟡 中 | `database.py:28-67` | `init_schema()` 内建表与迁移逻辑混在同一函数，且迁移仅支持单列追加 | 将迁移脚本按版本号拆分，增加 `schema_version` 用户表做版本追踪 |
| 🟡 中 | `database.py:70-103` | 所有 `get_*` 函数打开连接后，若执行抛出异常则 `conn.close()` 不会被执行 | 统一使用 `try: ... finally: conn.close()` 或封装上下文管理器 |
| 🟢 低 | `models.py:7` | `Contact.id` 为必填字段且无默认值，但数据库表使用 `AUTOINCREMENT` | 改为 `id: Optional[int] = None`，便于后续扩展写入 DAO |
| 🟢 低 | `init_db.py:61-62` | `insert_sample_data()` 使用 `DELETE FROM` 无条件清空所有表，不重置自增计数器 | 增加 `--force` 参数避免误删生产数据；或重置 `sqlite_sequence` |

**结论**: "数据与展示完全解耦" **已真正落地**。主要改进空间在于连接生命周期安全和迁移策略的可扩展性。

---

### P2: TUI 查看器实现

#### 亮点
- **D03 布局比例严格实现**：`app.py` 中三栏 `#section1`、`#section2`、`#section3` 高度分别为 `2fr`、`2fr`、`1fr`，与 DECISIONS.md D03 完全一致。
- **ContentSwitcher 就地切换体验流畅**：`ExperiencePanel` 与 `OtherPanel` 在同一容器内切换列表与详情视图，交互路径短且直观。
- **Textual 消息冒泡机制运用得当**：`DetailView.BackPressed` 通过命名约定处理器自动接收，父子组件间无需直接引用，耦合度低。
- **ClickableDataTable 空区域过滤完善**：通过 `event.style.meta` 检查 `out_of_bounds` 与有效行范围，避免误触发。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `detail_view.py` 第1、50行 | **D08 决策与实现不一致**：DECISIONS.md D08 明确要求 Back 按钮使用 `Static("←")`，但代码实际使用了 `Button("←")` | 将 `Button` 替换为 `Static("←")`，并移除 Button 相关 CSS |
| 🟡 中 | 全部 Panel 的 `compose()` | **数据库查询在 `compose()` 中同步执行**：四个 Panel 均在 `compose()` 中同步调用数据库查询函数，若查询耗时会阻塞应用启动 | 将数据加载移至 `on_mount()` 中的异步 Worker 执行 |
| 🟡 中 | `clickable_table.py` 第10行 | **依赖 Textual 内部私有 API**：代码访问了 `self._data`，这是 `DataTable` 的私有属性，版本升级时可能更名或移除 | 统一使用公共 API `len(self.rows)` 替代 `len(self._data)` |
| 🟢 低 | `contact_panel.py` 第49行 | **Phone 类型跳过的意图不明**：`if c.type == "Phone": continue` 未附加任何注释 | 添加注释说明跳过 Phone 的原因 |
| 🟢 低 | `detail_view.py` 第79行 | `on_key` 事件处理器类型注解缺失 | 将签名改为 `def on_key(self, event: events.Key) -> None:` |

---

### P3: Web 查看器与 PDF 导出

#### 亮点
- **Markdown 渲染入口统一**：两端均使用 `md_lib.markdown()`（D05）。
- **PyMuPDF Story API 选型合理**：规避了 fpdf2 的中文断行与字体管理问题（D01）。
- **布局适配清晰**：PDF 模板主动将 flexbox 双栏改为 `<table>` 两栏，符合 Story API 的 CSS 支持限制。
- **交互设计简洁**：Web 端的 `toggleDetail` 折叠脚本轻量，无外部依赖。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `web_viewer.py` 第 83, 88, 104 行<br>`pdf_exporter.py` 第 165, 166, 178, 192 行 | 大量使用 `\| safe` 过滤器输出 `md_lib.markdown()` 结果。`markdown.markdown()` 默认不转义原始 HTML 标签，若数据库内容被污染将产生 XSS | 使用 `markdown.markdown()` 配合 `bleach.clean()`，或对用户提供的内容先 `html.escape()` 再渲染 |
| 🔴 高 | `web_viewer.py` 第 92, 107, 123 行<br>`pdf_exporter.py` 第 168, 181, 195 行 | **隐形文字注入（D04）**。HTML 中硬编码了带有零宽空格拆解的隐藏文本，可被 ATS、PDF 文本提取、屏幕阅读器捕获 | 彻底移除所有隐形文字注入，存在严重的信誉与伦理风险 |
| 🟡 中 | `web_viewer.py` 第 170–176 行<br>`pdf_exporter.py` 第 245–254 行 | **动态属性污染**。直接在 ORM 对象上动态添加 `detail_html` / `summary_html` 属性，破坏了模型封装 | 使用独立的 dataclass 或字典传递渲染结果 |
| 🟡 中 | `web_viewer.py` 第 21–143 行<br>`pdf_exporter.py` 第 8–200 行 | **模板未真正复用**。D01 声称"共享结构"，但实际维护了两套独立的内联 Jinja2 模板字符串，CSS 与 HTML 结构大量重复 | 将公共 HTML 结构提取为共享的 Jinja2 模板文件 |
| 🟡 中 | `pdf_exporter.py` 第 203–212 行 | **`_strip_duplicate_heading` 仅在 PDF 端应用**，Web 端无此逻辑，导致同一数据源在两端的渲染结果不一致；且实现采用精确字符串匹配，对大小写、标点敏感 | 在两端统一应用；改用正则匹配；添加空内容保护 |
| 🟡 中 | `web_viewer.py` 第 17 行 | `DB_PATH` 定义后未使用，成为死代码 | 删除未使用的 `DB_PATH` 变量 |
| 🟢 低 | `pdf_exporter.py` 第 269–283 行 | `export_pdf` 无任何异常处理。若 HTML malformed、磁盘不可写或 Story API 内部失败，会直接抛出未捕获异常 | 添加 `try/except/finally` 块，确保 `writer.close()` 在异常时仍被调用 |
| 🟢 低 | `web_viewer.py` 第 7–15 行<br>`pdf_exporter.py` 第 222–232 行 | 联系人拆分逻辑在两个文件中几乎完全相同，未抽离为公共函数 | 将联系人处理逻辑提取到 `cv_app/utils.py` 中 |

---

### P4: Web 编辑器

#### 亮点
- 表名与列名通过 `TABLE_SCHEMAS` 白名单进行校验，限制了 SQL 注入的攻击面。
- 部分 SQL 条件参数使用了占位符 `?` 进行参数化查询。
- 后端使用 Flask Jinja2 的 `render_template_string` 默认开启自动 HTML 转义。
- 提供了实时 Markdown 预览与 toolbar，提升了编辑体验。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | 第 8 行 | `secret_key` 硬编码为 `"cv-web-editor-secret-key"` | 从环境变量读取，如 `app.secret_key = os.environ.get("FLASK_SECRET_KEY")` |
| 🔴 高 | `save`、`delete` 端点 | 无任何 CSRF Token 保护，攻击者可构造恶意页面诱导执行未授权写/删操作 | 引入 `Flask-WTF` 或在表单中手动生成/校验 CSRF token |
| 🔴 高 | `mdToHtml` → `inline()` (第 265–266 行) | `inline()` 未对原始文本进行 HTML 实体编码，用户输入 `<img src=x onerror=alert(1)>` 会直接作为 HTML 执行 | 在 `inline()` 入口处先对 `t` 调用 `esc()`；或引入 `marked.js` + DOMPurify |
| 🔴 高 | `mdToHtml` → link 处理 (第 266 行) | 链接正则 `[text](url)` 中的 `url` 未过滤协议，可注入 `javascript:alert(1)` | 对 URL 进行白名单校验（仅允许 `http/https/mailto/tel`） |
| 🟡 高 | `index()` (第 285 行)、`edit()` (第 297 行)、`save()` (第 327、331 行)、`delete()` (第 348 行) | 使用 f-string 动态拼接 SQL 表名/列名 | 虽然已通过 `TABLE_SCHEMAS` 白名单校验，但仍属危险模式 |
| 🟡 高 | `save()` 端点 (第 322 行) | 无任何输入校验：字段长度、必填项、`sort_order` 数值类型均未校验 | 添加服务端校验逻辑：限制字段最大长度、校验 `sort_order` 为有效整数 |
| 🟡 中 | `save()` (第 334 行)、`delete()` (第 351 行) | `except Exception as e` 过于宽泛，会吞掉所有异常，并将原始异常信息暴露给用户 | 仅捕获预期的数据库异常，记录日志，不向用户暴露内部错误详情 |
| 🟡 中 | `mdToHtml` (第 238–241 行) | 代码块逻辑仅处理单行，不支持多行围栏代码块 | 实现多行围栏代码块状态机 |
| 🟡 中 | `index()` (第 280–288 行) | 数据库连接 `db.close()` 不在 `try/finally` 中，若查询异常可能导致连接泄漏 | 使用 `with get_db() as db:` 上下文管理器 |
| 🟢 低 | `mdPrefix()` (第 214–224 行) | 仅对光标所在单行添加前缀，用户选中文本跨多行时只有当前行受影响 | 遍历选区覆盖的所有行，批量添加/移除前缀 |
| 🟢 低 | 全局模板 | `HTML_HEAD`/`INDEX_TEMPLATE`/`EDIT_TEMPLATE` 以超长字符串硬编码在 Python 中 | 将模板提取为独立的 `.html` 文件 |

---

### P5: CLI 入口与多模式管理

#### 亮点
- **延迟导入 `textual_serve`**：`--tui-web` 分支内才导入 `Server`，避免将 `textual-serve` 变成全局硬依赖。
- **默认绑定本地地址**：`--host` 默认为 `127.0.0.1`，符合最小暴露面原则。
- **`if…elif…else` 分发链**：保证一次调用只会进入单一模式。
- **KeyboardInterrupt 优雅退出**：`--tui-web` 模式下捕获 `KeyboardInterrupt` 并静默退出。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🟡 中 | `main.py:19-23` | 模式标志（`--pdf`, `--web`, `--edit`, `--tui-web`）并非真正互斥。用户同时传入多个标志时，低优先级模式被静默忽略 | 使用 `argparse.add_mutually_exclusive_group()` 强制互斥 |
| 🟡 中 | `main.py:20,28-30` | `--full-detail` 仅在 `--pdf` 模式下有意义，但 CLI 允许与其他模式混用且无提示 | 在非 PDF 模式下传入 `--full-detail` 时打印警告 |
| 🟡 中 | `main.py:24-25,28-54` | `--host` 与 `--port` 在 `--pdf` 模式下完全无效，但 CLI 接受这些组合无提示 | 增加参数校验：若 `--pdf` 与 `--host`/`--port` 同时出现，给予用户提示 |
| 🟡 高 | `main.py:29` | `export_pdf()` 调用完全无 `try/except`。若路径不可写、磁盘满或 PyMuPDF 异常，程序直接抛出未捕获异常 | 包裹 `try/except`，输出友好错误信息并设置非零退出码 |
| 🟡 中 | `main.py:32-38` | `run_editor()` / `run_viewer()` 未处理端口占用（`OSError: [Errno 98]`） | 包裹 `try/except OSError`，提示用户端口已被占用 |
| 🟢 低 | `main.py:9` | `sys.path.insert(0, ...)` 在运行时修改 `sys.path`，副作用大 | 移除该行，改用包相对导入或 `python -m` 方式运行 |
| 🟢 低 | `main.py:6` | `subprocess` 被导入但整个文件中无任何引用 | 删除 `import subprocess` |
| 🟢 低 | `main.py:41-44` | `--tui-web` 的 `Server(command=...)` 使用字符串拼接命令，若路径含空格可能导致解析错误 | 使用 `shlex.join([sys.executable, script_path])` |
| 🟢 低 | `main.py:25,32-40` | 端口默认值逻辑（8080 / 5000）分散在三个 `elif` 分支中 | 提取常量 `DEFAULT_VIEWER_PORT = 8080`、`DEFAULT_EDITOR_PORT = 5000` |
| 🟢 低 | 测试覆盖 | `tests/` 目录下无任何针对 CLI 入口的单元测试 | 新增 `tests/test_cli.py` |

---

### P6: 测试与工程化

#### 亮点
- **fixture 实现了基本的 DB 隔离**：`temp_db` 通过 `tempfile.mkstemp` 创建临时 SQLite 数据库，测试结束后自动清理。
- **web_editor 集成测试覆盖了核心 CRUD**：对 index、add、save、delete、edit 五个路由均编写了测试用例。
- **pdf_exporter 单元测试粒度较细**：`_strip_duplicate_heading` 覆盖了 h1/h2/h3 匹配、非匹配、纯文本、空字符串四种场景。
- **AI 筛选测试具有业务针对性**：覆盖隐形文字文本提取、CSS 隐藏属性、关键词匹配提升、格式兼容性四个维度。

#### 关键问题
| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `tests/conftest.py` | `temp_db` 仅 monkeypatch 了 `db_module` 与 `editor_module` 的 `DB_PATH`，未处理 `cv_app.web_viewer` 模块。一旦该变量被实际使用，测试将直接操作生产数据库 | 统一所有模块从 `cv_app.database` 导入 `DB_PATH`；或在 fixture 中补充 monkeypatch |
| 🔴 高 | `tests/ai_screening_test.py` | 四个 pytest 测试函数**未声明 `temp_db` fixture**，直接调用 `_prepare_html()` 与 `view()`，隐式依赖生产数据库 `cv_data/resume.db` | 为四个测试函数添加 `temp_db` fixture 参数 |
| 🟡 中 | `tests/test_web_editor.py` | 多处使用硬编码 ID（`id=2` 更新 Email、`id=3` 删除 GitHub 等），完全依赖 seed data 的插入顺序 | 改为通过查询临时数据库获取实际 ID |
| 🟡 中 | `requirements.txt` | 所有依赖均为裸包名，无版本号、无哈希锁定 | 使用 `pip freeze` 或 `pip-tools` 生成带精确版本号的锁定文件 |
| 🟡 中 | `tests/ai_screening_test.py` | `remove_hidden()` 使用硬编码中文正则匹配隐形文字，与 HTML 模板强耦合；`test_config.json` 中的配置在测试中完全未被引用 | 将隐形文字片段提取到配置文件中，由测试读取 |
| 🟡 中 | `tests/test_database.py` | 仅测试了读取（R）路径，缺少对写入（CUD）操作的单元测试 | 补充 `insert_contact`、`update_experience` 等写入函数的独立单元测试 |
| 🟡 中 | `tests/test_web_editor.py` | 异常路径覆盖不足：未覆盖表单验证失败、数据库异常、XSS 防护等场景 | 补充负向用例：空 `type`/`value` 提交、`<script>` 标签注入、超长字符串等 |
| 🟢 低 | 项目根目录 | 未发现 CI/CD、lint、类型检查配置 | 引入 GitHub Actions 运行 pytest、ruff/black、mypy；添加 `pyproject.toml` |
| 🟢 低 | 项目根目录 | 缺少 TUI（Textual）交互测试 | 使用 Textual 的 `App.run_test()` 与 `Pilot` API 编写基础交互测试 |
| 🟢 低 | `main.py` | CLI 入口的参数解析与分支逻辑没有任何自动化测试 | 为 `main()` 编写单元测试：使用 `unittest.mock.patch('sys.argv')` 验证分支与函数调用 |

---

## 三、跨维度关联问题

以下问题在多个维度中被独立发现，说明是**系统性问题**，而非单点疏忽：

### 1. 动态属性污染（P1 + P3）
`web_viewer.py` 和 `pdf_exporter.py` 运行时给 `Experience` / `OtherInfo` dataclass 实例注入 `detail_html` / `summary_html` 属性。这破坏了：
- dataclass 的不可变契约（P1 子代理建议使用 `frozen=True`）
- "数据与展示解耦"的核心原则（P3 子代理明确指为"破坏模型封装"）

### 2. 模板/HTML 重复与 XSS（P3 + P4）
P3 发现 Web/PDF 两端模板未真正共享（D01 声称共享），且均使用 `| safe` 输出未过滤的 Markdown HTML。P4 发现 Web Editor 的前端 `mdToHtml` 同样未做 HTML 转义。这说明**整个项目的 HTML 输出层都缺乏统一的 XSS 防御策略**。

### 3. DB_PATH 死代码与测试隔离漏洞（P3 + P6）
P3 发现 `web_viewer.py` 第 17 行定义了 `DB_PATH` 但从未使用。P6 发现 `conftest.py` 的 `temp_db` 未 monkeypatch 该变量，且 `ai_screening_test.py` 的测试未使用 fixture 直接操作生产数据库。这两个问题相互放大：一旦 `web_viewer.py` 开始使用自身的 `DB_PATH`，测试将直接破坏生产数据。

### 4. D08 决策与实现不一致（P2）
P2 子代理明确指出 `detail_view.py` 使用了 `Button("←")`，但 DECISIONS.md D08 明确要求使用 `Static("←")`，且状态标记为"已实施"。这是**文档与代码的直接矛盾**。

---

## 四、逐模块评分卡

| 模块 | 评分 | 核心问题 |
|---|---|---|
| `models.py` | ⭐⭐⭐⭐⭐ | 干净纯粹，无展示耦合 |
| `database.py` | ⭐⭐⭐⭐☆ | 连接管理缺 try/finally，迁移策略可扩展性不足 |
| `pdf_exporter.py` | ⭐⭐⭐☆☆ | XSS 风险、模板重复、动态属性污染、隐形文字硬编码、无异常处理 |
| `web_viewer.py` | ⭐⭐⭐☆☆ | XSS 风险、模板重复、DB_PATH 死代码、联系人拆分逻辑重复 |
| `web_editor.py` | ⭐⭐☆☆☆ | XSS、硬编码密钥、无 CSRF、无输入校验、异常处理过宽、SQL f-string 拼接 |
| `app.py` / widgets | ⭐⭐⭐⭐☆ | TUI 架构良好，D08 实现与决策不一致 |
| `main.py` | ⭐⭐⭐⭐☆ | CLI 清晰，模式互斥校验缺失，PDF 分支无错误边界 |
| `tests/` | ⭐⭐⭐⭐☆ | 策略合理，fixture 隔离有漏洞，硬编码 ID 脆弱，缺少 TUI/CLI/异常测试 |

---

## 五、优先修复建议（Top 10）

| 优先级 | 问题 | 影响维度 | 修复成本 |
|---|---|---|---|
| 1 | **修复 Web Editor 前端 XSS**（`mdToHtml` 未转义） | P4 | 低（替换为 marked.js + DOMPurify） |
| 2 | **修复 Web/PDF 端 XSS**（`\| safe` + markdown 不转义 HTML） | P3 | 低（启用 bleach 或 safe_mode） |
| 3 | **密钥外置 + CSRF 保护** | P4 | 中（引入 Flask-WTF） |
| 4 | **消除动态属性污染**（改用 ViewModel/字典） | P1, P3 | 中 |
| 5 | **补齐 DAO 的连接安全**（try/finally 或上下文管理器） | P1 | 低 |
| 6 | **统一 Markdown 渲染逻辑**（`_strip_duplicate_heading` 两端应用） | P3 | 低 |
| 7 | **Web Editor 输入校验**（长度、类型、枚举白名单） | P4 | 低 |
| 8 | **CLI 模式互斥校验 + PDF 异常捕获** | P5 | 低 |
| 9 | **锁定依赖版本** | P6 | 低 |
| 10 | **DetailView Back 按钮与 D08 对齐** | P2 | 低 |

---

## 六、最佳实践推荐

| 实践 | 推荐方案 | 优先级 |
|---|---|---|
| XSS 防御统一 | 全项目引入 `bleach` 对 Markdown 输出消毒 | 高 |
| 安全扫描 | `bandit`（检测 SQL 注入、硬编码密钥） | 高 |
| Lint & Format | `ruff` + `ruff format` | 高 |
| 类型检查 | `mypy --strict` | 高 |
| 依赖锁定 | `pip-tools` 或 `uv pip compile` | 高 |
| 配置管理 | `pydantic-settings` 管理环境变量配置 | 中 |
| TUI 测试 | `textual.pilot.Pilot` 做端到端交互测试 | 中 |
| CI/CD | GitHub Actions 运行 pytest + ruff + mypy | 中 |

---

*报告结束。本报告完全基于 6 份本地子代理报告（`reviews/review_p1_data_layer.md` 至 `review_p6_tests.md`）汇总而成，未依赖可能被截断的会话上下文记忆。*


---

## 七、问题处理记录

以下记录基于代码审查报告，按章节逐项确认处理结果。

### P1: 数据层与模型设计

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | `get_connection()` 无连接池 | ✅ 修改 | 新增 `get_db()` 上下文管理器（`@contextmanager`），所有 `get_*()` 与 `init_schema()` 改用 `with get_db() as conn:` |
| 2 | `init_schema()` 建表与迁移混合 | ✅ 修改 | 引入 `schema_version` 表做版本追踪；新增 `_get_schema_version()` / `_set_schema_version()` 辅助函数；现有 `category` 列迁移封装为 version 1 |
| 3 | `get_*` 函数缺少 `try/finally` | ✅ 已解决 | 由 `get_db()` 上下文管理器的 `finally: conn.close()` 顺带覆盖 |

**提交**: `f5b4dba` refactor(database): add context manager and schema versioning

---

### P2: TUI 查看器实现

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | D08 Back 按钮实现与决策不一致 | ✅ 修改文档 | 代码保持 `Button("←")`（功能更完整，自带键盘/无障碍支持），更新 DECISIONS.md D08 记录为实际方案 |
| 2 | Panel `compose()` 中同步数据库查询 | ❌ 不改 | 当前数据量极小（几行到几十行），查询毫秒级完成，不阻塞体验 |
| 3 | `clickable_table.py` 使用私有 API `self._data` | ✅ 修改 | `len(self._data)` → `len(self.rows)`，改用公共 API |

**提交**: `afc5142` refactor(tui): replace private API; update D08 decision doc

---

*记录更新日期: 2026-05-17*

### P3: Web 查看器与 PDF 导出

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | `\| safe` XSS 风险 | ❌ 不改 | 本地单人使用，不上外网，攻击面极小 |
| 2 | 隐形文字注入 | ❌ 不改 | 保留 D04 功能，用户明确要求 |
| 3 | 动态属性污染 | ✅ 修改 | 新增 `RenderedExperience` / `RenderedOtherInfo` ViewModel dataclass，`web_viewer.py` 和 `pdf_exporter.py` 统一使用，不再动态注入属性 |
| 4 | 模板未复用 | ❌ 不改 | Web 浏览器与 PyMuPDF Story API 渲染引擎差异大（flexbox/px vs table/pt），独立模板更务实 |
| 5 | `_strip_duplicate_heading` 仅 PDF 端应用 | ❌ 不改 | Web 端未出现重复标题问题，数据本身已规避 |
| 6 | `DB_PATH` 死代码 | ✅ 修改 | 删除 `web_viewer.py` 中未使用的 `DB_PATH` 变量 |

**提交**: `28226a4` refactor(web/pdf): add ViewModel dataclasses; remove dead code

---

*记录更新日期: 2026-05-17*

### P4: Web 编辑器

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | 硬编码 `secret_key` | ✅ 修改 | 改为 `os.environ.get("FLASK_SECRET_KEY") or os.urandom(16)`，本地使用无感知 |
| 2 | 无 CSRF 保护 | ❌ 不改 | localhost 单人使用，无跨站攻击场景 |
| 3 | `mdToHtml` → `inline()` 未转义 HTML | ✅ 修改 | 新增 `sanitizeHtml()` 前端函数，白名单过滤危险标签（script、img onerror 等） |
| 4 | 链接 URL 未过滤协议 | ✅ 修改 | `inline()` 链接替换增加协议白名单（http/https/mailto/tel），其他协议不生成 `<a>` 标签 |
| 5 | f-string 动态拼接 SQL | ❌ 不改 | `TABLE_SCHEMAS` 白名单已严格限制表名和列名 |
| 6 | `save()` 无输入校验 | ❌ 不改 | 空字符串不影响数据库稳定性，只影响展示效果 |
| 7 | `except Exception` 过于宽泛 | ✅ 修改 | 收窄为 `except sqlite3.Error`，其他异常正常抛出 |
| 8 | `mdToHtml` 代码块仅单行 | ✅ 修改 | 实现多行围栏代码块状态机（`inCodeBlock` 跟踪） |
| 9 | `index()` 连接不在 try/finally | ✅ 修改 | 删除 `web_editor.py` 本地 `get_db()`，统一导入 `database.get_db()` 上下文管理器 |

**提交**: `42cc4f4` refactor(web_editor): security hardening and code quality improvements

---

*记录更新日期: 2026-05-17*

### P5: CLI 入口与多模式管理

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | 模式标志非互斥 | ❌ 不改 | 多模式混用是用户误操作，影响小 |
| 2 | `--full-detail` 可与非 PDF 混用 | ❌ 不改 | 影响极小，用户很快会发现无效果 |
| 3 | `--host`/`--port` 在 PDF 无效 | ❌ 不改 | 用户不会这样用 |
| 4 | `export_pdf()` 无异常处理 | ❌ 不改 | 本地使用，路径通常可写 |
| 5 | 端口占用未处理 | ✅ 修改 | Web Editor、Web Viewer、TUI Web 三模式均添加 `try/except OSError`，友好提示 + `sys.exit(1)` |

**提交**: `c349468` feat(cli): handle port-in-use errors gracefully

---

*记录更新日期: 2026-05-17*

### P6: 测试与工程化

| # | 原问题 | 决策 | 处理方式 |
|---|--------|------|----------|
| 1 | `conftest.py` 未 monkeypatch `web_viewer` | ✅ 已自动解决 | P3 中已删除 `web_viewer.py` 的 `DB_PATH`，统一使用 `database.DB_PATH`，`temp_db` 只需 monkeypatch 一处 |
| 2 | `ai_screening_test.py` 未声明 `temp_db` | ✅ 修改 | 四个测试函数添加 `temp_db` fixture 参数，消除对生产数据库的隐式依赖 |
| 3 | `test_web_editor.py` 硬编码 ID | ✅ 修改 | 新增 `_get_contact_id()` helper，通过数据库查询获取实际 ID，消除对插入顺序的依赖 |
| 4 | `requirements.txt` 无版本号 | ❌ 不改 | 个人项目，当前版本工作正常，升级方便 |
| 5 | `remove_hidden()` 硬编码中文正则 | ❌ 不改 | 隐形文字内容固定，测试稳定 |
| 6 | `test_database.py` 缺少写入测试 | ❌ 不改 | `web_editor.py` 集成测试已覆盖 CRUD 写入路径 |
| 7 | `test_web_editor.py` 异常路径覆盖不足 | ✅ 修改 | 新增 `TestConsistency`：验证 `sqlite3.Error` 捕获后仍显示 flash 消息 + `sanitizeHtml` 函数存在性验证 |

**提交**: `24768fa` test: improve test isolation and consistency coverage

---

*记录更新日期: 2026-05-17*
