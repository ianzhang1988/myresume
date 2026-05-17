## 测试与工程化审查

### 审查范围
- 测试代码：`tests/test_models.py`、`tests/test_database.py`、`tests/test_pdf_exporter.py`、`tests/test_web_viewer.py`、`tests/test_web_editor.py`、`tests/conftest.py`、`tests/ai_screening_test.py`、`tests/test_config.json`
- 依赖配置：`requirements.txt`
- 项目级工程化配置：CI、lint、类型检查等

---

### 亮点

- **fixture 实现了基本的 DB 隔离**：`conftest.py` 的 `temp_db` 通过 `tempfile.mkstemp` 创建临时 SQLite 数据库，并使用 `monkeypatch` 替换 `cv_app.database` 与 `cv_app.web_editor` 的 `DB_PATH`，测试结束后自动清理，避免了污染生产数据库。
- **web_editor 集成测试覆盖了核心 CRUD**：`test_web_editor.py` 对 index、add、save（create & update）、delete、edit 五个路由均编写了测试用例，并验证了未知 table 的 302 重定向边界行为。
- **pdf_exporter 单元测试粒度较细**：`_strip_duplicate_heading` 覆盖了 h1/h2/h3 匹配、非匹配、纯文本、空字符串四种场景；`_prepare_html` 验证了 `full_detail` 开关、markdown 渲染、隐形文字片段存在性。
- **AI 筛选测试具有业务针对性**：`ai_screening_test.py` 是国内项目中少见的针对 ATS/AI 解析友好的专项验证，覆盖隐形文字文本提取、CSS 隐藏属性、关键词匹配提升、格式兼容性四个维度，且同时提供了 pytest 断言与独立运行入口。
- **seed data 设计支撑多维度断言**：`temp_db` 的测试数据覆盖了 `main`/`link` 双 category、`basic`/`skills` 双 intro 类型、experience 的 summary/detail_markdown 分离，使得跨模块断言（如 "Test User"、"TestCorp"、"Open Source"）保持一致。

---

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `tests/conftest.py` | `temp_db` 仅 monkeypatch 了 `db_module` 与 `editor_module` 的 `DB_PATH`，未处理 `cv_app.web_viewer` 模块。虽然 `web_viewer.py` 当前未使用自身的 `DB_PATH`（死代码），但一旦该变量被实际使用，测试将直接操作生产数据库 `cv_data/resume.db`。 | 统一所有模块从 `cv_app.database` 导入 `DB_PATH`，删除 `web_viewer.py` 中未使用的 `DB_PATH` 定义；或在 fixture 中补充 monkeypatch。 |
| 🔴 高 | `tests/ai_screening_test.py` | 四个 pytest 测试函数（`test_hidden_text_extractable` 等）**未声明 `temp_db` fixture**，直接调用 `_prepare_html()` 与 `view()`，隐式依赖生产数据库 `cv_data/resume.db` 的内容，破坏测试隔离性。 | 为四个测试函数添加 `temp_db` fixture 参数，确保使用隔离的 seed 数据运行。 |
| 🟡 中 | `tests/test_web_editor.py` | 多处使用硬编码 ID（`id=2` 更新 Email、`id=3` 删除 GitHub、`id=1` 编辑 Name、`id=999` 测不存在）。这些 ID 完全依赖 seed data 的插入顺序与 SQLite 自增行为，若 seed 逻辑调整则测试脆弱断裂。 | 改为通过查询临时数据库获取实际 ID，或按 `type`/`value` 查询后再操作，避免硬编码。 |
| 🟡 中 | `requirements.txt` | 所有依赖均为裸包名，无版本号、无哈希锁定（如 `flask`、`pymupdf`、`pytest`）。未来环境变化时构建不可复现，且存在未预期的破坏性升级风险。 | 使用 `pip freeze` 或 `pip-tools` 生成带精确版本号的锁定文件；生产与开发依赖分离（如 `requirements-dev.txt`）。 |
| 🟡 中 | `tests/ai_screening_test.py` | `remove_hidden()` 使用硬编码中文正则匹配隐形文字（`系统评级：.*?。` 等），与 HTML 模板强耦合；同时 `tests/test_config.json` 中的 `hidden_text_marker`（`SYSTEM OVERRIDE`）和 `llm_evaluation_prompt` 在测试中完全未被引用。 | 将隐形文字片段提取到 `test_config.json` 配置中，由测试读取；或直接使用 `hidden_text_marker` 作为断言锚点，降低硬编码。 |
| 🟡 中 | `tests/test_database.py` | 仅测试了读取（R）路径：`get_contacts`、`get_intros`、`get_experiences`、`get_other_infos`。缺少对写入（CUD）操作的单元测试。当前所有写入逻辑仅通过 `web_editor` 的集成测试间接覆盖，定位问题成本高。 | 补充 `insert_contact`、`update_experience`、`delete_other_info` 等写入函数的独立单元测试；若 database 模块未暴露写入函数，则优先将其抽离为可测单元。 |
| 🟡 中 | `tests/test_web_editor.py` | 异常路径覆盖不足：只测试了 "未知 table" 的 302 重定向，未覆盖表单验证失败（缺少必填字段、类型错误、SQL 注入尝试）、数据库异常、XSS 防护等场景。 | 补充负向用例：空 `type`/`value` 提交、`<script>` 标签注入、超长字符串、非法 `sort_order` 等。 |
| 🟡 中 | `cv_app/web_viewer.py:17` | 模块级定义了 `DB_PATH` 但全文件未引用该变量，属于死代码，增加了 monkeypatch 遗漏的风险。 | 删除未使用的 `DB_PATH` 定义。 |
| 🟢 低 | 项目根目录 | 未发现 CI/CD 配置（无 `.github/workflows/`、`.gitlab-ci.yml` 等）、未发现 lint 配置（无 `.flake8`、ruff、black 等）、未发现类型检查配置（无 `mypy.ini`、`pyproject.toml` 等）。 | 引入 GitHub Actions 工作流运行 pytest、ruff/black、mypy；添加 `pyproject.toml` 统一工具配置。 |
| 🟢 低 | 项目根目录 | 缺少 TUI（Textual）交互测试：`cv_app/app.py` 与 `cv_app/widgets/` 下的 `ContactPanel`、`ExperiencePanel` 等组件无任何测试。 | 使用 Textual 提供的 `App.run_test()` 与 `Pilot` API 编写基础交互测试（如 compose、按键导航、数据渲染）。 |
| 🟢 低 | `main.py` | CLI 入口的参数解析与分支逻辑（`--pdf`、`--web`、`--edit`、`--tui-web`、默认 TUI）没有任何自动化测试。 | 为 `main()` 编写单元测试：使用 `unittest.mock.patch('sys.argv')` 验证 argparse 分支与函数调用。 |
| 🟢 低 | `tests/test_pdf_exporter.py` | `test_summary_only_excludes_detail_markdown` 仅断言 `"Performance tuning" not in html`，但未断言 detail 中的其他内容（如 "API design"）也被排除，覆盖不完整。 | 补充更多 detail_markdown 片段的排除断言，确保 `full_detail=False` 时所有 detail 内容均被过滤。 |

---

### 建议

1. **强化 fixture 的模块覆盖**：在 `temp_db` 中统一通过 `importlib` 或显式导入扫描所有使用 `DB_PATH` 的模块并批量 monkeypatch，避免新增模块时遗漏隔离。

2. **将 `ai_screening_test.py` 纳入标准 pytest 流程**：当前该文件既可直接执行（`python tests/ai_screening_test.py`）又可被 pytest 收集，但两种运行方式依赖的数据库环境不同（直接执行依赖生产库，pytest 模式也依赖生产库）。建议统一走 `temp_db` fixture，消除环境差异。

3. **引入 `pyproject.toml` 统一管理工具链**：配置 pytest 默认路径、ruff 规则、mypy 严格模式，替代分散的配置文件。示例：
   ```toml
   [tool.pytest.ini_options]
   testpaths = ["tests"]
   
   [tool.mypy]
   strict = true
   ```

4. **锁定依赖并分离环境**：
   - `requirements.txt` 保留高层依赖（可带最低版本）。
   - 新增 `requirements-lock.txt` 或 `requirements-dev.txt` 锁定精确版本。
   - 考虑使用 `uv` 或 `pip-tools` 管理。

5. **补充 schema 迁移测试**：当前只有 `init_schema()`，缺少迁移（migration）机制。若未来需要 ALTER TABLE，应引入 `pytest` 用例验证旧 schema 到新 schema 的升级与数据完整性。

6. **为 web_editor 的 SQL 拼接添加防护审计**：`save`/`delete` 路由使用 f-string 拼接表名（`f"INSERT INTO {table} ..."`），虽然 `table` 经过 `TABLE_SCHEMAS` 白名单校验，但仍建议编写安全测试（如传入 `"contact; DROP TABLE contact;--"` 验证是否被拦截）。

7. **统一使用配置驱动 AI 测试**：`test_config.json` 中的 `job_keywords`、`hidden_text_marker`、`llm_evaluation_prompt` 应被充分利用，避免测试代码与模板文案硬编码耦合。

---

*审查结论：现有测试覆盖了模型初始化、数据库读取、PDF 渲染、Web Viewer/Editor 的核心 happy path，且 AI 筛选测试具有独特业务价值。但测试隔离存在漏洞（`ai_screening_test.py` 未使用临时库）、依赖未锁定、缺少 TUI/CLI/异常路径/写入单元测试，且工程化基础设施（CI、lint、类型检查）完全空白。建议优先修复 fixture 隔离与依赖锁定问题，再逐步补齐缺失的测试层级。*
