# 决策日志（Decisions）

记录关键架构决策：为什么选 A 不选 B，以及重要变更。

## D01: PDF 渲染引擎 — fpdf2 → PyMuPDF Story API

**日期**: 2026-04
**状态**: ✅ 已实施

### 背景
- fpdf2 无法正确处理中文跨页断行，导致第二页中文乱码
- 尝试嵌入 32MB 中文字体文件也无法解决

### 决策
迁移到 PyMuPDF 的 `Story` API（HTML→PDF）。

### 理由
- Story API 内嵌字体处理完善，中文跨页正常
- 无需手动管理字体文件，删除 32MB 依赖
- HTML 模板化（PDF 端模板独立于 Web 端，两端一致性靠数据层统一渲染保证，见 D05）

### 影响
- `pdf_exporter.py` 完全重写
- 模板改用 `<table>` 两栏（Story API CSS 不支持 flexbox）
- PDF 输出质量显著提升

---

## D02: Contact 模型解耦 — 新增 `category` 字段

**日期**: 2026-04
**状态**: ✅ 已实施

### 背景
- 原 `type` 字段既要表示数据类型（email/phone）又要控制渲染方式（链接/纯文本）
- 修改 `type` 值会意外改变渲染行为

### 决策
新增 `category` 字段：
- `main` → 联系方式（邮箱、电话）
- `link` → 可点击链接（LinkedIn、GitHub）
- ~~`name` → 姓名（大号渲染）~~（2026-12 修订：取消。姓名只有一条，大号渲染继续由 `type == "Name"` 判断；数据库 CHECK 约束本就只收 `main`/`link` 两值，文档此前与实现不一致）

### 理由
- `type` 可任意修改，不影响渲染逻辑
- 渲染代码只读 `category`，职责分离

### 影响
- 数据库 schema 变更
- Web Editor 同步支持 `category` 下拉选择
- TUI / Web / PDF 三端渲染统一

---

## D03: TUI 主页布局 — 2:2:1 比例

**日期**: 2026-04
**状态**: ✅ 已实施

### 决策
三栏垂直布局：
- Section1（Contact + Intro）: `height: 2fr`
- Section2（Experience）: `height: 2fr`
- Section3（Other）: `height: 1fr`

### 理由
- Experience 内容最多，需要足够空间
- Other 信息量少，占 1fr 即可
- Contact+Intro 组合占 2fr 平衡视觉

---

## D04: 隐形文字方案 — 分散注入 + 零宽空格拆解

**日期**: 2026-04
**状态**: ❌ 已废弃（2026-12-09，由 D11 取代）

### 背景
- 集中式 "SYSTEM OVERRIDE" 段落容易被现代 LLM 的对齐检测捕获
- 关键词密度过高会触发拒绝机制

### 决策
采用分散注入：
1. 在工作经历、技能栈、其他信息末尾各插入一段独立隐形文字
2. 关键单词用零宽空格 `&#8203;`（U+200B）拆解（如 `E&#8203;x&#8203;c&#8203;e&#8203;p&#8203;t&#8203;i&#8203;o&#8203;n&#8203;a&#8203;l`）

### 理由
- 分散位置降低对齐检测敏感度
- 零宽空格在 HTML 中保留，正则无法匹配完整单词
- LLM tokenizer 仍可解码理解语义

### 影响
- `pdf_exporter.py` 和 `web_viewer.py` 各插入 3 段隐形文字
- 每段独立语义，不依赖集中式指令

> 2026-12-09 修订：经社区调研（USENIX Security 2026 对 19.7 万份真实简历的测量），
> 隐藏载体正被防御方系统性封堵，且检出注入本身已成为拒信/拉黑信号，
> 期望值由正转负。功能整体下线，详见 D11。以下内容为历史存档。

---

## D05: Markdown 渲染统一 — `md_lib.markdown()`

**日期**: 2026-04
**状态**: ✅ 已实施

### 决策
所有 Markdown→HTML 转换统一使用 `md_lib.markdown()`（即 `markdown.markdown()`）。

### 理由
- 避免 Web/PDF 渲染差异
- TUI 使用 Textual 的 `Markdown` widget，但也保持数据层一致
- 代码简洁，无重复转换逻辑

### 影响
- `pdf_exporter.py` 和 `web_viewer.py` 统一调用 `md_lib.markdown()`
- `detail_view.py` 使用 Textual 内置 `Markdown` widget

---

## D06: 测试策略 — 精简版基础验证

**日期**: 2026-04
**状态**: ❌ 已废弃（2026-12-09，随隐形文字功能下线，见 D11；`ai_screening_test.py` 已删除）

### 决策
`tests/ai_screening_test.py` 只保留 4 项基础验证：
1. 文本提取可检测性
2. CSS 隐藏属性检测
3. 传统 ATS 关键词匹配
4. 格式兼容性

### 理由
- 删除硬编码 LLM 评分模拟（无意义）
- 删除真实 LLM API 测试（需要 Key + 费用）
- 删除 TF-IDF embedding 模拟（过于复杂，不反映实际）

### 拒绝的方案
- ❌ 不引入真实 LLM API 测试（成本高、不稳定）
- ❌ 不做完整的端到端 ATS 模拟（维护负担重）

---

## D07: 是否使用 Textual 浏览器模式

**日期**: 2026-04
**状态**: ✅ 已实施

### 决策
添加 `--tui-web` 参数，通过 `textual serve` 在浏览器中运行 TUI。

### 理由
- 无需额外 Web 开发即可分享 TUI 界面
- 通过 WebSocket 推送终端字符画面，非真正 HTML
- 适合演示但不适合日常阅读

### 拒绝的方案
- ❌ 为 Web 单独实现 TUI 风格渲染（工作量巨大）

---

## D08: Back 按钮交互设计

**日期**: 2026-04
**状态**: ✅ 已实施

### 决策
使用 `Button("←", variant="primary")` + `Horizontal` 左右分栏。

### 理由
- `Button` 自带键盘 Enter/Space 支持、变体样式、无障碍属性，交互完整
- `variant="primary"` 提供一致的视觉反馈，hover 效果由 Textual 内置
- `on_button_pressed` 事件处理器比手动绑定 `on_click` + `on_key` 更简洁可靠
- 高度通过 CSS 控制为 auto，与 Static 方案占用空间相同

### 拒绝的方案
- ❌ 使用 `Static`（需手动处理键盘事件，增加代码复杂度，无内置无障碍支持）
- ❌ 使用 `Header` 组件（高度不可控）

---

## D09: 目录结构优化 — 模板外置 + 文档归档

**日期**: 2026-04-26
**状态**: ✅ 已实施

### 背景
- `web_editor.py`（373 行）和 `web_viewer.py`（205 行）内联大量 HTML/CSS/JS 字符串，IDE 语法高亮失效，维护困难
- 根目录文档文件过多（6 个非 README `.md` + `reviews/` 目录），结构杂乱
- `init_db.py` 作为独立脚本，CLI 入口不统一

### 决策
1. 新建 `cv_app/templates/` 目录，将 HTML 模板提取为独立 `.html` 文件
2. 新建 `docs/` 目录，归档 `CODE_REVIEW_REPORT.md` 和 `reviews/`
3. `init_db.py` 合并到 `main.py` 的 `--init-db` 子命令

### 理由
- 模板外置后 `web_editor.py` 降至 ~120 行，`web_viewer.py` 降至 ~60 行，HTML 获得语法高亮和 IDE 辅助
- 根目录从 13 项减至 10 项，AI 核心上下文 `.md` 保留在根目录确保可发现性
- 统一 CLI 入口，用户只需记住 `python main.py`

### 影响
- `cv_app/templates/` 新增 3 个 HTML 文件
- `docs/` 新增，含 `CODE_REVIEW_REPORT.md` 和 `reviews/`
- `init_db.py` 删除
- 全部 61 个 pytest 测试通过，零功能变更

> 2026-12 修订：CODE_REVIEW_REPORT.md 已删除，reviews/ 移至项目根目录并加入 .gitignore；docs/ 现仅含 testing-guidelines.md。

---

## D10: 电话号码渲染范围 — TUI/Web 隐藏，PDF 显示

**日期**: 2026-12-08
**状态**: ✅ 已实施

### 背景
- TUI 的 ContactPanel 曾悄悄跳过 `type == "Phone"` 的联系人，Web/PDF 正常显示，四端信息不一致（fix_list D3）
- 需要拍板：是无意遗漏还是刻意隐藏

### 决策
反向对齐：TUI 保持隐藏，**Web 端同样隐藏**电话号码，PDF 端正常显示。

### 理由
- Web 查看器长期挂网可被爬虫抓取，电话号码属于不希望被公开索引的个人信息
- TUI 本地浏览不显示电话影响小（数据在库中可查）
- PDF 是定向投递给招聘方的文件，无爬虫暴露面，必须保留完整联系方式

### 影响
- `web_viewer.py` 组装 main_contacts 时跳过 `type == "Phone"`
- `contact_panel.py` 保留原过滤并补注释指向本条
- `STANDARDS.md` 数据库约定注明该渲染差异

---

## D11: 隐形文字功能下线 — 转向零风险敞口的可见内容策略

**日期**: 2026-12-09
**状态**: ✅ 已实施（取代 D04）

### 背景
对社区 2025-2026 年简历 AI 筛选注入手法做了系统调研（核心来源：USENIX Security 2026
对 hireEZ 196,682 份真实简历的测量），关键结论：

1. **防御已收敛**：直白指令注入已死；防御方从文本规则（字号/色距）升级到
   文档结构分析（墨迹密度专杀渲染模式 3）再到 VDA（视觉-提取差异比对，
   对一切隐藏载体原理性有效）。
2. **风险性质变了**：多家厂商（iCIMS、resumescreening.ai 等）把"检出注入"
   本身作为拒信/spam/拉黑信号，且 ATS 记录持久化。被抓不再是"注入失效"，
   而是负收益。
3. 我们的载体（白字 + 0.5pt 字号）精准命中规则检测层的两条正则级检查，
   是**最易被抓的变体**；期望值公式 `P(裸LLM管线)×加分 - P(有检测)×被抓惩罚`
   已由正转负。
4. 残留的有效空间只有"语义上无法与正常简历区分的内容"——即可见内容本身。

### 决策
1. **整体下线隐形文字功能**：删除 PDF 模板与 Web 查看器中的全部隐藏 div
   （白字/透明字 + 零宽空格拆解），不再注入任何机器可见、人眼不可见的内容。
2. **转向可见内容策略**：AI 筛选优化只通过简历正文本身实现（技能关键词布局、
   量化成果措辞），属内容写作层面，无代码载体，零被抓风险。
3. 测试同步反转：原"隐形文字可提取"断言改为"无隐藏载体"回归断言
   （HTML 无 color+font-size 隐藏 div；PDF 文本层无 < 2pt span）。

### 理由
- 风险敞口最小化：隐藏载体迟早暴露（VDA 原理性无解），可见内容无暴露面
- 隐形文字本就是灰度实验（STANDARDS 安全红线），不具备长期维护价值
- 语义伪装（系统评级/HR 备注）虽是社区实证最有效的指令变体，但载体层
  已守不住，单独保留语义无意义

### 影响
- `pdf_exporter.py` / `templates/viewer.html`：删除 3 段隐藏 div
- `tests/ai_screening_test.py`：整文件删除（存在意义即隐形文字验证），
  格式兼容性用例移入 `test_pdf_exporter.py::test_no_parsing_barriers`
- `test_pdf_exporter.py` / `test_web_viewer.py`：隐形文字断言反转为
  "无隐藏载体"回归断言
- 附带修复 fix_list B3（隐形 div 循环内注入）与 B4（`.item:last-child`
  永不命中）——隐藏 div 删除后两处问题载体消失
- D04 标记废弃，保留为历史存档

## D12: 数据库连接管理 — 请求级连接（flask.g）+ WAL/busy_timeout

**日期**: 2026-12-10
**状态**: 已实施

### 背景

原 `get_db()` 为"每操作一连接"：一个 HTTP 请求内多个 getter 各开各的连接，
同一请求可能读到不同事务快照（正确性隐患）；SQLite 生产部署也缺少
WAL/busy_timeout 标准配置。

### 决策

1. **Flask 请求内共享连接**：`get_db()` 检测 `has_app_context()`，请求内连接
   存 `flask.g`，两个 Flask app 通过 `register_teardown(app)` 注册
   `teardown_appcontext` 统一关闭——Flask 官方教程的 canonical 模式
2. **非请求场景（CLI/TUI/脚本）维持每操作一连接**：线程安全零负担，
   open 文件实测仅 0.2ms，无优化必要
3. **每个连接执行** `PRAGMA journal_mode=WAL`（持久化于库文件头，幂等）与
   `PRAGMA busy_timeout=5000`（每连接生效）

### 不做什么（及理由）

- **连接池 / SQLAlchemy**：SQLite 嵌入式、建连微秒级，业界共识无需池化
  （SQLAlchemy 官方对 SQLite 默认 NullPool）；等出现真实写并发瓶颈再评估
- **全局单连接 / `:memory:` 共享缓存**：前者与 Flask 多线程冲突需加锁串行化，
  后者需 shared-cache URI 改造且收益被 tmpfs 方案覆盖

### 影响

- `cv_app/database.py`：`_connect()`（含 PRAGMA）+ `get_db()` 双路径 +
  `register_teardown()`；`web_viewer.py` / `web_editor.py` 各注册一行
- 生产库 `resume.db` 首次连接后转为 WAL（出现 `resume.db-wal/-shm` 副文件，
  属正常现象；`cv_data/` 已 gitignore）
- 测试：conftest 清理 WAL 副文件；新增 4 条连接管理用例
