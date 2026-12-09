# 加入以下prompt，这是我对你的要求
- 如果还未读取README.md 文件，那么读取文件回忆项目目标
- 从待改进部分，去读当前的任务，做必要的分析
  - 首先分析是否合理，有没有重大的脱离当前项目结构的问题，如果有与我交流确认。没有就继续。
  - 计划要做的事情，分成具体的步骤内容。
  - 如果可以并行完成，则使用子agent来加速生产速度。
- 目前项目的概念多了，所以你需要更关注待改进部分范围的修改，对于不在范围中但是你倾向于顺手改的地方，你不要直接改，而是把建议给我，让我来判断。
- 完成修改后，更新本文档

# 待改进

（当前无）

# 已完成的改进项
（保留最近三条，完成的条目放到 finished_improvement.md 中归档）

1. 隐形文字功能下线（社区调研后拍板） | ✅ 调研（子 agent 网络调研 + USENIX Sec'26 测量论文）：隐藏载体期望值由正转负（检出即拒信/拉黑信号，VDA 对一切隐藏载体原理性有效），拍板走零风险敞口的可见内容策略；删除 PDF 模板与 viewer.html 共 6 段隐藏 div，删 `tests/ai_screening_test.py`（格式兼容性用例移入 test_pdf_exporter），隐形文字断言反转为“无隐藏载体”回归断言（HTML 无 color+font-size 隐藏 div、PDF 文本层无 <2pt span）；新增 D11、D04 标记废弃；STANDARDS 安全红线改为禁止重新引入；附带消解 fix_list B3/B4（2026-12-09）
2. `reviews/test_report.md` 测试改进（29 条行动清单全量） | ✅ 按报告完成：P0 安全（ai_screening `run_tests()` temp 库化+删幻觉配置、S8 SQL 注入值落库回归、S9 服务端转义回归、隐形文字断言全部改属性断言不锁措辞/CSS 值）；P1 回归（旧库升级测试、CHECK 约束契约、CLI E1/E3 回归——A1/E1-3/D1/D2 上轮已修故直接绿）；P2 覆盖（新建 `test_main_cli.py` CLI 分派骨架 11 用例、`test_tui_app.py` TUI 3 用例破零、web_viewer 全走路由+联系人拆分/锚点/空库/转义、pdf B1-B5 边界与接线+C1 真实 PDF 文本层 ZWSP 验证、编辑器写路径升级 DB 状态断言+PRG+表单契约）；P3 简化（conftest seed 乱序救活排序橡皮图章、删恒真/回显/弱断言约 20 例、同构用例 parametrize 合并）。用例 79→101，全绿 ~15s；TUI 约定 asyncio.run 包装不装 pytest-asyncio（已写入 STANDARDS）；J1/J2 XSS 正则等 4 项依赖未修复 bug 的用例按拍板跳过（见下方"待 bug 修复后补测"）（2026-12-09）
3. `reviews/fix_list.md` A1/B1/B2/C3/C4/C5/D1-3/E1-3/F1-5（16 条程序性错误） | ✅ 全部修复：schema_version 单行读写（MAX+先删后插）；PDF 模板 autoescape；Web 端详情标题去重（新 `text_utils.py` 共享）；编辑器 number 列空串转 0/非整数拒存、category/section_type 改下拉、删死代码 DB_PATH；TUI 单击恰好发射 1 次 RowSelected（光标预移方案，pilot 实测）、详情页焦点交 Back 按钮修复 Esc；电话 TUI/Web 隐藏 PDF 显示（拍板反向对齐，新增 D10）；CLI 按 errno 区分端口占用/删死代码/`--pdf ""` 报错；文档失真 F1-F5 修正（D04 修正依赖未在范围的 B3，暂缓）。新增 13 用例（2026-12-08）
# 未来可选增强（计划中）
- `models.py` | `Intro`/`Experience`/`OtherInfo` 的 `id` 与 `Contact` 情况相同（必填无默认值） | 如认可可同样改为 `Optional[int] = None` 并移到末尾，保持四个模型一致
- **待 bug 修复后补测**（test_report 行动清单中本轮按拍板跳过的 4 项，修复对应 bug 后补回归测试）：
  - ~~J1/J2 sanitizeHtml 两条 XSS 通道的正则行为测试~~ ← 已作废：C1/C2 已拍板不修（2026-12-08，仅本人单机使用）
  - ~~旧库升级后 category CHECK 约束测试~~ ← 已作废：A3 已拍板接受现状（2026-12），迁移 1 不会改为重建表
  - PDF 导出异常路径测试（无残缺文件残留） ← 依赖 need_lg2 S1 原子写修复
  - ~~B7 隐形段数契约测试~~ ← 已作废：隐形文字功能 2026-12-09 下线（D11）
- 范围外建议（本轮发现，未改）：`fitz` import 有 FutureWarning，可全局改 `import pymupdf`
