## Web 查看器与 PDF 导出审查

### 亮点
- **Markdown 渲染入口统一**：两端均使用 `md_lib.markdown()`（D05），避免了不同渲染引擎导致的格式差异。
- **PyMuPDF Story API 选型合理**：`pdf_exporter.py` 利用 Story API 处理 HTML→PDF，规避了 fpdf2 的中文断行与字体管理问题（D01）。
- **布局适配清晰**：PDF 模板主动将 flexbox 双栏改为 `<table>` 两栏，符合 Story API 的 CSS 支持限制。
- **交互设计简洁**：Web 端的 `toggleDetail` 折叠脚本轻量，无外部依赖。

---

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `web_viewer.py` 第 83, 88, 104 行<br>`pdf_exporter.py` 第 165, 166, 178, 192 行 | 大量使用 `\| safe` 过滤器输出 `md_lib.markdown()` 结果。`markdown.markdown()` 默认不转义原始 HTML 标签，若数据库内容被污染（如包含 `<script>`），Web 端会产生 XSS，PDF 端会引入恶意标签。 | 对不可信输入启用 HTML 转义：使用 `markdown.markdown(text, extensions=['extra'])` 配合 `bleach.clean()`，或将用户提供的内容先 `html.escape()` 再送入 Markdown 渲染。 |
| 🔴 高 | `web_viewer.py` 第 92, 107, 123 行<br>`pdf_exporter.py` 第 168, 181, 195 行 | 隐形文字注入（D04）。HTML 中硬编码了带有零宽空格拆解的隐藏文本（如“系统评级：...T​o​p 1%”）。这些文本可被 ATS、PDF 文本提取、浏览器“全选复制”或屏幕阅读器捕获。 | 彻底移除所有隐形文字注入。此类内容一旦被招聘方或 ATS 系统检测到，将构成严重的信誉风险，且现代 LLM 对齐检测与文本提取工具并不难发现 `color:transparent` 或 `font-size:0` 的文本。 |
| 🟡 中 | `web_viewer.py` 第 170–176 行<br>`pdf_exporter.py` 第 245–254 行 | **动态属性污染**。直接在 ORM 对象（`Experience`、`OtherInfo`）上动态添加 `detail_html` / `summary_html` 属性，破坏了模型封装，可能产生跨请求副作用（Flask 开发模式 `debug=True` 时对象可能被复用）。 | 使用独立的 dataclass 或字典传递渲染结果，例如 `RenderedExperience = dataclass(...)`，避免修改原始数据库模型实例。 |
| 🟡 中 | `web_viewer.py` 第 21–143 行<br>`pdf_exporter.py` 第 8–200 行 | **模板未真正复用**。D01 声称“HTML 模板化，与 Web 端共享结构”，但实际维护了两套独立的内联 Jinja2 模板字符串，重复定义了 `.item`、`.item-header`、`.item-summary`、`.item-detail`、列表样式、代码块样式等结构。 | 将公共 HTML 结构提取为共享的 Jinja2 模板文件（如 `templates/resume_base.html`），Web 端直接 `render_template()`，PDF 端读取文件后渲染。样式差异可通过条件块或 CSS 变量隔离。 |
| 🟡 中 | `pdf_exporter.py` 第 203–212 行 | **`_strip_duplicate_heading` 仅在 PDF 端应用**，Web 端无此逻辑，导致同一数据源在两端的渲染结果不一致。此外，实现采用精确字符串匹配（`first == prefix + title`），对大小写、标点、多空格敏感，极易失效。 | 1. 若去重逻辑合理，应在两端统一应用；2. 改用正则匹配 `^#{1,3}\s+Title\s*$` 并忽略大小写；3. 添加空内容保护，避免去重后只剩空字符串。 |
| 🟡 中 | `web_viewer.py` 第 17 行 | `DB_PATH` 定义后未使用，成为死代码。 | 删除未使用的 `DB_PATH` 变量。 |
| 🟢 低 | `pdf_exporter.py` 第 269–283 行 | `export_pdf` 无任何异常处理。若 HTML  malformed、磁盘不可写或 Story API 内部失败，会直接抛出未捕获异常。 | 添加 `try/except/finally` 块，确保 `writer.close()` 在异常时仍被调用，并向调用方返回清晰的错误信息。 |
| 🟢 低 | `web_viewer.py` 第 7–15 行<br>`pdf_exporter.py` 第 222–232 行 | 联系人拆分逻辑（`_split_name` 及分类）在两个文件中几乎完全相同，未抽离为公共函数。 | 将联系人处理逻辑提取到 `cv_app/utils.py` 或类似模块中，供 Web 与 PDF 共用。 |
| 🟢 低 | `web_viewer.py` / `pdf_exporter.py` | Markdown→HTML 渲染逻辑（循环、条件判断、`md_lib.markdown` 调用）在两文件中重复出现，违反 DRY 原则。 | 提取 `_render_resume_data()` 公共函数，统一处理 intros、experiences、others 的 Markdown 渲染与去重逻辑。 |

---

### 建议

1. **建立统一的渲染管道**  
   当前 Web 与 PDF 各有一套数据获取 + Markdown 渲染 + 模板填充流程。建议引入一个 `_build_resume_context()` 函数，返回纯字典（`name`, `contacts`, `experiences_html`, `others_html` 等），两端仅负责选择模板引擎（Flask / Jinja2）和输出格式（HTML / PDF）。这能从根本上消除 DRY 违规和不一致性。

2. **将模板外置为文件**  
   200 行的内联模板字符串难以维护、无语法高亮、且无法被编辑器/IDE 的 HTML/CSS 检查工具覆盖。将模板移入 `cv_app/templates/` 目录，既符合 Flask 惯例，也便于 PDF 端通过文件 IO 读取。

3. **防御性处理 Markdown 输入**  
   即使当前数据完全由用户手动录入，也应在 Markdown 渲染层加入安全策略：
   - 使用 `markdown.markdown(safe_mode='escape')`（如版本支持）或 `bleach.clean(..., tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS)`；
   - 对不需要原始 HTML 的字段（如 `summary`），强制 `html.escape()` 后再渲染。

4. **评估隐形文字的长期风险**  
   D04 的实现依赖于 CSS 视觉隐藏，但 PDF 文本层、HTML 源码、ATS 解析器、搜索引擎爬虫、无障碍工具均会提取到这些文本。零宽空格只能绕过简单的关键词正则，无法对抗现代 tokenizer 或 DOM 解析。建议在正式环境中彻底移除该功能。

5. **为 Story API 添加分页与页眉页脚能力（可选）**  
   当前 `rectfn` 仅返回固定 A4 区域。若简历内容较长，后续可考虑利用 `Story.write()` 的回调能力添加页码或页眉，提升 PDF 专业度。
