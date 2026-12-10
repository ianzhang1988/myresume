# 加入以下prompt，这是我对你的要求
- 如果还未读取README.md 文件，那么读取文件回忆项目目标
- 从待改进部分，去读当前的任务，做必要的分析
  - 首先分析是否合理，有没有重大的脱离当前项目结构的问题，如果有与我交流确认。没有就继续。
  - 计划要做的事情，分成具体的步骤内容。
  - 如果可以并行完成，则使用子agent来加速生产速度。
- 目前项目的概念多了，所以你需要更关注待改进部分范围的修改，对于不在范围中但是你倾向于顺手改的地方，你不要直接改，而是把建议给我，让我来判断。
- 完成修改后，更新本文档

# 待改进

1. 

# 已完成的改进项
（保留最近三条，完成的条目放到 finished_improvement.md 中归档）

1. experience 表加职位字段 | ✅ 迁移 3（`ALTER TABLE ADD COLUMN position TEXT NOT NULL DEFAULT ''`，新建表同步加列）；全链路：`Experience`/`RenderedExperience` 模型、`get_experiences`、`variants.py` 快照列与关键词复验列、编辑器 schema（含一条「头衔真实范围内向 JD 靠拢」提示）、四端渲染 `时间 — 公司 · 职位`（空职位不出分隔符，TUI 表格加 Position 列）、示例数据职位独立成列（原 summary 开头粗体职位前缀移除）。真实库副本迁移实测通过（main() 启动自动跑 init_schema，下次启动即升级）；测试：版本断言 2→3、变体字段集/表单契约/seed 同步，新增 viewer 职位头渲染（含空职位分支）与 PDF 文本层职位断言，155→156 全绿（2026-12-10）
2. 编辑页写作提示升级 | ✅ 排查确认提示功能早已存在（`3fc3cf7`），用户看不到系 host 编辑器旧进程缓存模块级 `TABLE_SCHEMAS`（模板逐请求读盘但 hints 在内存），重启即恢复；随后按反馈两轮迭代：① `.hint` 字号 12→14px、色 #888→#555；② 提示从单句升级为要点清单（hints 值改字符串列表，模板渲染 `<ul class="hint"><li>`，intro 按 section_type 切换逻辑不变），内容从 `docs/ai-screening-guide.md` 按字段蒸馏 2-4 条可执行要点（basic 4 条/skills 3 条/experience 3+2 条/other 2+1 条），`web_editor.py` 加注「hints 是 guide 蒸馏」注释保单一出处语义；测试锁结构+关键词不锁整句故零改动，155 用例全绿（2026-12-10）
3. 未来可选增强三条（models id 统一 / PDF 原子写 / pymupdf 改名） | ✅ `Intro`/`Experience`/`OtherInfo` 的 `id` 改为 `Optional[int] = None` 移到末尾（与 `Contact` 一致，构造点全为关键字传参无影响）；`export_pdf` 改原子写（同目录 tempfile + `os.replace`，异常时清临时文件不留残缺、不覆盖旧文件），新增 S1 异常路径用例；`import fitz` 全局改 `import pymupdf as fitz`（pdf_exporter + 测试），FutureWarning 消除。用例 154→155 全绿（2026-12-10）

# 未来可选增强（计划中）
（当前无）
