# CV 项目 Code Review 计划

**审查日期**: 2026-05-17  
**审查方法**: 分阶段独立分析 → 结果写入本地文件 → 主代理基于本地文件汇总  
**审查范围**: `./CV` 完整代码库

---

## 一、项目目的

构建一个**四端输出**的简历展示与编辑工具，核心原则是**数据（SQLite）与展示完全解耦**。一份数据源同时驱动 TUI / Web / PDF 三种输出，Web Editor 让非技术人员也能维护简历内容。

---

## 二、审查维度与文件对照

| 维度编号 | 审查目标 | 输出文件 | 审查的源文件 | 核心关注点 |
|---|---|---|---|---|
| P1 | 数据层与模型设计 | `review_p1_data_layer.md` | `cv_app/models.py`<br>`cv_app/database.py`<br>`init_db.py` | dataclass 设计、DAO 模式、schema 迁移、连接管理、seed 数据策略、数据-展示是否真正解耦 |
| P2 | TUI 查看器实现 | `review_p2_tui_viewer.md` | `cv_app/app.py`<br>`cv_app/widgets/contact_panel.py`<br>`cv_app/widgets/intro_panel.py`<br>`cv_app/widgets/experience_panel.py`<br>`cv_app/widgets/other_panel.py`<br>`cv_app/widgets/detail_view.py`<br>`cv_app/widgets/clickable_table.py` | CSS 布局（D03）、组件交互（Detail Switch）、代码与 DECISIONS.md 一致性（D08）、ClickableDataTable 实现、数据库查询是否在 compose() 中同步执行 |
| P3 | Web 查看器与 PDF 导出 | `review_p3_web_pdf.md` | `cv_app/web_viewer.py`<br>`cv_app/pdf_exporter.py` | HTML/CSS 模板是否真正复用（D01）、Markdown 渲染一致性（D05）、PyMuPDF Story API 使用、隐形文字注入（D04）、XSS 风险、动态属性污染 |
| P4 | Web 编辑器 | `review_p4_web_editor.md` | `cv_app/web_editor.py` | SQL 注入风险、XSS、CSRF 保护、硬编码密钥、输入校验、Markdown toolbar 实现、异常处理 |
| P5 | CLI 入口与多模式管理 | `review_p5_cli.md` | `main.py` | argparse 设计、模式互斥、端口默认值、tui-web serve 实现、sys.path 副作用、错误处理 |
| P6 | 测试与工程化 | `review_p6_tests.md` | `tests/test_models.py`<br>`tests/test_database.py`<br>`tests/test_pdf_exporter.py`<br>`tests/test_web_viewer.py`<br>`tests/test_web_editor.py`<br>`tests/conftest.py`<br>`tests/ai_screening_test.py`<br>`tests/test_config.json`<br>`requirements.txt` | fixture 设计、测试覆盖率、硬编码 ID 问题、AI 筛选验证合理性、依赖版本管理、缺失测试（TUI/CLI/异常路径）、工程化基础设施（CI/lint/类型检查） |

---

## 三、执行流程

1. **并行启动 6 个 coder 子代理**，每个子代理负责一个维度
2. **每个子代理**阅读分配的源文件 → 结构化分析 → 将报告写入对应的 `review_p*.md` 文件
3. **主代理读取 6 份本地报告**，基于文件内容（不依赖可能被截断的会话上下文）做汇总
4. **生成最终报告** `CODE_REVIEW_REPORT_FINAL.md`

---

## 四、输出文件清单

```
CV/reviews/
├── review_plan.md              ← 本文件
├── review_p1_data_layer.md     ← P1: 数据层与模型设计
├── review_p2_tui_viewer.md     ← P2: TUI 查看器实现
├── review_p3_web_pdf.md        ← P3: Web 查看器与 PDF 导出
├── review_p4_web_editor.md     ← P4: Web 编辑器
├── review_p5_cli.md            ← P5: CLI 入口与多模式管理
└── review_p6_tests.md          ← P6: 测试与工程化

CV/
└── CODE_REVIEW_REPORT_FINAL.md  ← 基于上述 6 份报告的汇总报告
```

---

## 五、审查原则

- **只读分析**：所有子代理均不修改任何源文件
- **基于本地文件汇总**：最终报告完全基于 `review_p*.md` 本地文件内容，不依赖可能被截断的会话上下文记忆
- **结构化输出**：每份报告均包含"亮点 / 问题表格 / 建议"三部分
