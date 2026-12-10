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

1. 未来可选增强三条（models id 统一 / PDF 原子写 / pymupdf 改名） | ✅ `Intro`/`Experience`/`OtherInfo` 的 `id` 改为 `Optional[int] = None` 移到末尾（与 `Contact` 一致，构造点全为关键字传参无影响）；`export_pdf` 改原子写（同目录 tempfile + `os.replace`，异常时清临时文件不留残缺、不覆盖旧文件），新增 S1 异常路径用例；`import fitz` 全局改 `import pymupdf as fitz`（pdf_exporter + 测试），FutureWarning 消除。用例 154→155 全绿（2026-12-10）
2. 隐形文字功能下线（社区调研后拍板） | ✅ 调研（子 agent 网络调研 + USENIX Sec'26 测量论文）：隐藏载体期望值由正转负（检出即拒信/拉黑信号，VDA 对一切隐藏载体原理性有效），拍板走零风险敞口的可见内容策略；删除 PDF 模板与 viewer.html 共 6 段隐藏 div，删 `tests/ai_screening_test.py`（格式兼容性用例移入 test_pdf_exporter），隐形文字断言反转为“无隐藏载体”回归断言（HTML 无 color+font-size 隐藏 div、PDF 文本层无 <2pt span）；新增 D11、D04 标记废弃；STANDARDS 安全红线改为禁止重新引入；附带消解 fix_list B3/B4（2026-12-09）
3. `reviews/test_report.md` 测试改进（29 条行动清单全量） | ✅ 按报告完成：P0 安全（ai_screening `run_tests()` temp 库化+删幻觉配置、S8 SQL 注入值落库回归、S9 服务端转义回归、隐形文字断言全部改属性断言不锁措辞/CSS 值）；P1 回归（旧库升级测试、CHECK 约束契约、CLI E1/E3 回归——A1/E1-3/D1/D2 上轮已修故直接绿）；P2 覆盖（新建 `test_main_cli.py` CLI 分派骨架 11 用例、`test_tui_app.py` TUI 3 用例破零、web_viewer 全走路由+联系人拆分/锚点/空库/转义、pdf B1-B5 边界与接线+C1 真实 PDF 文本层 ZWSP 验证、编辑器写路径升级 DB 状态断言+PRG+表单契约）；P3 简化（conftest seed 乱序救活排序橡皮图章、删恒真/回显/弱断言约 20 例、同构用例 parametrize 合并）。用例 79→101，全绿 ~15s；TUI 约定 asyncio.run 包装不装 pytest-asyncio（已写入 STANDARDS）；J1/J2 XSS 正则等 4 项依赖未修复 bug 的用例按拍板跳过（见下方"待 bug 修复后补测"）（2026-12-09）

# 未来可选增强（计划中）
（当前无）
