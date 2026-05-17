## Web 编辑器审查

### 亮点
- 表名与列名通过 `TABLE_SCHEMAS` 白名单进行校验，限制了 SQL 注入的攻击面。
- 部分 SQL 条件参数使用了占位符 `?` 进行参数化查询（如 `WHERE id = ?`）。
- 后端使用 Flask Jinja2 的 `render_template_string` 默认开启自动 HTML 转义，降低了模板渲染层面的 XSS 风险。
- 提供了实时 Markdown 预览与 toolbar，提升了编辑体验。
- 已包含基础 pytest 测试覆盖增删改查流程。
- 移动端 viewport 与基础响应式样式已配置。

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 严重 | 第 8 行 | `secret_key` 硬编码为 `"cv-web-editor-secret-key"` | 从环境变量读取，如 `app.secret_key = os.environ.get("FLASK_SECRET_KEY")` |
| 严重 | `save`、`delete` 端点 | 无任何 CSRF Token 保护，攻击者可构造恶意页面诱导管理员执行未授权写/删操作 | 引入 `Flask-WTF` 或在表单中手动生成/校验 CSRF token |
| 严重 | `mdToHtml` → `inline()` (第 265–266 行) | `inline()` 未对原始文本进行 HTML 实体编码，用户输入 `<img src=x onerror=alert(1)>` 会直接作为 HTML 执行 | 在 `inline()` 入口处先对 `t` 调用 `esc()`，再进行 Markdown 标记替换；或引入成熟库如 `marked.js` + DOMPurify |
| 严重 | `mdToHtml` → link 处理 (第 266 行) | 链接正则 `[text](url)` 中的 `url`（`$2`）未过滤协议与转义，可注入 `javascript:alert(1)` | 对 URL 进行白名单校验（如仅允许 `http/https/mailto/tel`），并对 href 值进行 HTML 属性转义 |
| 高 | `index()` (第 285 行)、`edit()` (第 297 行)、`save()` (第 327、331 行)、`delete()` (第 348 行) | 使用 f-string 动态拼接 SQL 表名/列名 | 虽然已通过 `TABLE_SCHEMAS` 白名单校验，但仍属危险模式。应最小化动态 SQL 拼接范围，并确保白名单常量不可被运行时篡改 |
| 高 | `save()` 端点 (第 322 行) | 无任何输入校验：字段长度、必填项、`sort_order` 数值类型均未校验 | 添加服务端校验逻辑：限制字段最大长度、校验 `sort_order` 为有效整数、校验必填字段非空 |
| 中 | `save()` (第 334 行)、`delete()` (第 351 行) | `except Exception as e` 过于宽泛，会吞掉所有异常（包括编程错误），并将原始异常信息暴露给用户 | 仅捕获预期的数据库异常（如 `sqlite3.IntegrityError`），并记录日志，不向用户暴露内部错误详情 |
| 中 | `mdToHtml` (第 238–241 行) | 代码块逻辑仅处理单行（以 `` ``` `` 开头的行），不支持多行围栏代码块 | 实现多行围栏代码块状态机，或在 UI 中明确标注“仅支持单行代码” |
| 中 | `index()` (第 280–288 行) | 数据库连接 `db.close()` 不在 `try/finally` 中，若查询异常可能导致连接泄漏 | 使用 `with get_db() as db:` 上下文管理器或 `try/finally` 确保连接关闭 |
| 低 | `mdPrefix()` (第 214–224 行) | 仅对光标所在单行添加前缀，用户选中文本跨多行时，只有当前行受影响 | 遍历选区覆盖的所有行，批量添加/移除前缀，提升编辑体验 |
| 低 | 全局模板 | `HTML_HEAD`/`INDEX_TEMPLATE`/`EDIT_TEMPLATE` 以超长字符串硬编码在 Python 中 | 将模板提取为独立的 `.html` 文件，使用 `render_template` 渲染，提高可维护性 |

### 建议
- **引入 `Flask-WTF`**：可同时解决 CSRF 保护、表单校验和模板渲染的规范化问题。
- **重构 `mdToHtml`**：如果手写 Markdown 解析器，必须先对所有文本做 HTML 实体转义，再进行标记替换；更安全的做法是引入 `marked.js` 并配合 `DOMPurify` 进行净化。
- **配置外置化**：将 `secret_key`、数据库路径等敏感/环境相关配置移入环境变量或独立配置文件。
- **精细化异常处理**：区分业务异常、数据库约束异常与系统异常，仅向用户展示友好的错误消息，同时将详细堆栈记录到日志。
- **SQL 动态拼接治理**：即使白名单校验降低了风险，也应在代码注释中明确标注动态拼接的原因，并考虑将表名映射为固定枚举，禁止任何运行时字符串插值进入 SQL。
