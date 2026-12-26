# 已完成改进项归档

> 从 `need_improve.md` 迁移的历史完成条目（该文件仅保留最近三条）。

## 2026-12-08

1. `main.py` `insert_sample_data()` | 无条件 `DELETE FROM` 清空所有表且不重置自增计数器 | ✅ 表非空时需 `--init-db --force` 确认覆盖，否则报错退出；清空后重置 `sqlite_sequence`；新增 `tests/test_main_init_db.py` 3 个用例
1. `database.py` | `get_connection()` 无连接池且已成无调用方的 legacy 死代码 | ✅ 已删除该函数；连接池按原结论留待未来并发需求出现时再评估
1. `database.py` | 所有 `get_*` 函数异常时 `conn.close()` 不执行 | ✅ 经核实已在前期重构中修复：全部改用 `get_db()` 上下文管理器（try/finally 保证关闭），含 `web_editor.py`
1. `models.py` | `Contact.id` 为必填字段且无默认值，但数据库表使用 `AUTOINCREMENT` | ✅ 改为 `id: Optional[int] = None` 并移至字段末尾（dataclass 默认值字段须后置；全部构造点为关键字传参，无影响）；新增用例验证缺省构造（2026-12-08）
1. `database.py` | `init_schema()` 内建表与迁移逻辑混在同一函数，且迁移仅支持单列追加 | ✅ 经核实 `schema_version` 版本追踪此前已存在；本次将迁移拆分为“每版本一个函数 + `MIGRATIONS` 注册表”结构，新增迁移只需写一个函数并注册一行；新增幂等性用例（2026-12-08）
1. `reviews/fix_list.md` A1/B1/B2/C3/C4/C5/D1-3/E1-3/F1-5（16 条程序性错误） | ✅ 全部修复：schema_version 单行读写（MAX+先删后插）；PDF 模板 autoescape；Web 端详情标题去重（新 `text_utils.py` 共享）；编辑器 number 列空串转 0/非整数拒存、category/section_type 改下拉、删死代码 DB_PATH；TUI 单击恰好发射 1 次 RowSelected（光标预移方案，pilot 实测）、详情页焦点交 Back 按钮修复 Esc；电话 TUI/Web 隐藏 PDF 显示（拍板反向对齐，新增 D10）；CLI 按 errno 区分端口占用/删死代码/`--pdf ""` 报错；文档失真 F1-F5 修正（D04 修正依赖未在范围的 B3，暂缓）。新增 13 用例（2026-12-08）

## 2026-12-09

1. 隐形文字功能下线（社区调研后拍板） | ✅ 调研（子 agent 网络调研 + USENIX Sec'26 测量论文）：隐藏载体期望值由正转负（检出即拒信/拉黑信号，VDA 对一切隐藏载体原理性有效），拍板走零风险敞口的可见内容策略；删除 PDF 模板与 viewer.html 共 6 段隐藏 div，删 `tests/ai_screening_test.py`（格式兼容性用例移入 test_pdf_exporter），隐形文字断言反转为“无隐藏载体”回归断言（HTML 无 color+font-size 隐藏 div、PDF 文本层无 <2pt span）；新增 D11、D04 标记废弃；STANDARDS 安全红线改为禁止重新引入；附带消解 fix_list B3/B4（2026-12-09）

1. `reviews/test_report.md` 测试改进（29 条行动清单全量） | ✅ 按报告完成：P0 安全（ai_screening `run_tests()` temp 库化+删幻觉配置、S8 SQL 注入值落库回归、S9 服务端转义回归、隐形文字断言全部改属性断言不锁措辞/CSS 值）；P1 回归（旧库升级测试、CHECK 约束契约、CLI E1/E3 回归——A1/E1-3/D1/D2 上轮已修故直接绿）；P2 覆盖（新建 `test_main_cli.py` CLI 分派骨架 11 用例、`test_tui_app.py` TUI 3 用例破零、web_viewer 全走路由+联系人拆分/锚点/空库/转义、pdf B1-B5 边界与接线+C1 真实 PDF 文本层 ZWSP 验证、编辑器写路径升级 DB 状态断言+PRG+表单契约）；P3 简化（conftest seed 乱序救活排序橡皮图章、删恒真/回显/弱断言约 20 例、同构用例 parametrize 合并）。用例 79→101，全绿 ~15s；TUI 约定 asyncio.run 包装不装 pytest-asyncio（已写入 STANDARDS）；J1/J2 XSS 正则等 4 项依赖未修复 bug 的用例按拍板跳过（2026-12-09）

## 2026-12-10

1. 未来可选增强三条（models id 统一 / PDF 原子写 / pymupdf 改名） | ✅ `Intro`/`Experience`/`OtherInfo` 的 `id` 改为 `Optional[int] = None` 移到末尾（与 `Contact` 一致，构造点全为关键字传参无影响）；`export_pdf` 改原子写（同目录 tempfile + `os.replace`，异常时清临时文件不留残缺、不覆盖旧文件），新增 S1 异常路径用例；`import fitz` 全局改 `import pymupdf as fitz`（pdf_exporter + 测试），FutureWarning 消除。用例 154→155 全绿（2026-12-10）
