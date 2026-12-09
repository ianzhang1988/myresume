# 工作约定（Standards）

## 编码规范

### Python
- 类型注解：`def func(x: str) -> int:`
- 函数名：`snake_case`
- 类名：`PascalCase`
- 常量：`UPPER_CASE`
- 避免裸 `except:`，用 `except SpecificError:`
- 长字符串拼接用括号隐式续行

### Textual CSS
- 布局选择器用 `id`（如 `#section1`），样式用类（如 `.highlight`）
- 容器高度用 `fr` 单位（`height: 2fr`）
- `border: none` 清除默认边框
- 避免在 `DataTable` 单元格中渲染 Markdown（不支持）

### Jinja2 模板
- HTML 属性用双引号
- CSS 颜色用 `#` 十六进制
- 不注入任何机器可见、人眼不可见的隐藏内容（隐形文字功能已下线，见 DECISIONS.md D11）

## 数据库约定

- `category` 字段含义（仅两个值，数据库 CHECK 约束强制）：
  - `main` → 联系方式（邮箱、电话等），纯文本渲染（默认值，代码不显式判断）
  - `link` → 可点击链接（LinkedIn、GitHub 等），三端渲染为超链接
- 姓名的大号渲染靠 `type == "Name"` 判断，不通过 `category`（category 没有 `name` 值）
- `type == "Phone"` 的联系人在 TUI 与 Web 端刻意隐藏（防爬虫抓取），仅 PDF 端显示，见 DECISIONS.md D10
- 已知差异：经 migration 1 从老库升级的表，`category` 列没有 CHECK 约束（SQLite 不支持给已有列补 CHECK，加列时漏写），非法值会被静默接受并按纯文本渲染；新库有约束。已拍板接受此差异（2026-12），录入主要靠编辑器侧把关
- `sort_order` 控制显示顺序，0 为最先
- `python main.py --init-db` 在表非空时拒绝执行，需加 `--force` 确认覆盖（防止误删数据）
- `--init-db` 清空表的同时重置 `sqlite_sequence` 自增计数器，避免脏数据与 id 漂移

## 测试策略

| 类型 | 方式 | 位置 |
|---|---|---|
| 手动冒烟测试 | `python main.py` 各模式跑一遍 | 本地 |
| 单元测试 | pytest | `tests/` |
| 一致性测试 | `tests/test_database.py` 等 | 自动化 |

写/改测试前必读 [docs/testing-guidelines.md](docs/testing-guidelines.md)，提交前按其质检清单自查。

TUI 测试约定：同步测试函数内用 `asyncio.run()` 包装 `App.run_test()` + Pilot 场景（见 `tests/test_clickable_table.py`），不引入 pytest-asyncio。

## 安全红线

- **绝不提交** `cv_data/resume.db`（已 `.gitignore`）
- **绝不提交** 大字体文件（之前已删除 32MB 字体）
- **禁止重新引入隐形文字/隐藏注入**：经调研其期望值已由正转负（检出即拒信/拉黑信号），见 DECISIONS.md D11；AI 筛选优化只走可见内容策略
- 不在代码中硬编码真实 API Key

## 依赖管理

- 用 **uv** 管理：`pyproject.toml`（依赖描述）+ `uv.lock`（锁定文件，提交 git）
- 运行时依赖：`textual` / `markdown` / `flask` / `pymupdf` / `jinja2`
- 开发依赖（`[dependency-groups] dev`）：`pytest` / `textual-dev`
- `requires-python = ">=3.12"`：host（3.12）与容器（3.13）共用一份 uv.lock
- 新增依赖用 `uv add <pkg>`（开发依赖加 `--group dev`），不手改锁文件；容器内命令需带 `UV_PROJECT_ENVIRONMENT=.venv-container`（见 AGENTS.md）
- 升级依赖是显式操作（`uv lock --upgrade`）：TUI 组件依赖 Textual 私有 API，升级 textual 后必须跑全套测试

## 文档维护

- 架构变更后同步更新 `PROJECT.md`
- 技术决策更新 `DECISIONS.md`
- 每次会话更新 `SESSION.md`
- 代码注释 > 外部文档（注释优先）
