# 加入以下prompt，这是我对你的要求
- 如果还未读取README.md 文件，那么读取文件回忆项目目标
- 从待改进部分，去读当前的任务，做必要的分析
  - 首先分析是否合理，有没有重大的脱离当前项目结构的问题，如果有与我交流确认。没有就继续。
  - 计划要做的事情，分成具体的步骤内容。
  - 如果可以并行完成，则使用子agent来加速生产速度。
- 目前项目的概念多了，所以你需要更关注待改进部分范围的修改，对于不在范围中但是你倾向于顺手改的地方，你不要直接改，而是把建议给我，让我来判断。
- 完成修改后，更新本文档

# 待改进
（暂无）

# 已完成的改进项
（保留最近三条，完成的条目放到 finished_improvement.md 中归档；35-118 已迁移归档）

1. `reviews/fix_list.md` A1/B1/B2/C3/C4/C5/D1-3/E1-3/F1-5（16 条程序性错误） | ✅ 全部修复：schema_version 单行读写（MAX+先删后插）；PDF 模板 autoescape；Web 端详情标题去重（新 `text_utils.py` 共享）；编辑器 number 列空串转 0/非整数拒存、category/section_type 改下拉、删死代码 DB_PATH；TUI 单击恰好发射 1 次 RowSelected（光标预移方案，pilot 实测）、详情页焦点交 Back 按钮修复 Esc；电话 TUI/Web 隐藏 PDF 显示（拍板反向对齐，新增 D10）；CLI 按 errno 区分端口占用/删死代码/`--pdf ""` 报错；文档失真 F1-F5 修正（D04 修正依赖未在范围的 B3，暂缓）。新增 13 用例，8 文件 79 用例全绿（2026-12-08）
2. `database.py` | `init_schema()` 内建表与迁移逻辑混在同一函数，且迁移仅支持单列追加 | ✅ 经核实 `schema_version` 版本追踪此前已存在；本次将迁移拆分为"每版本一个函数 + `MIGRATIONS` 注册表"结构，新增迁移只需写一个函数并注册一行；新增幂等性用例（2026-12-08）
3. `main.py` `insert_sample_data()` | 无条件 `DELETE FROM` 清空所有表且不重置自增计数器 | ✅ 表非空时需 `--init-db --force` 确认覆盖，否则报错退出；清空后重置 `sqlite_sequence`；新增 `tests/test_main_init_db.py` 3 个用例（2026-12-08）

# 未来可选增强（计划中）
- `models.py` | `Intro`/`Experience`/`OtherInfo` 的 `id` 与 `Contact` 情况相同（必填无默认值） | 如认可可同样改为 `Optional[int] = None` 并移到末尾，保持四个模型一致
- `reviews/fix_list.md` B3/B4 | 隐形文字在循环内注入（应为每区块 1 段共 3 段）、`.item:last-child` CSS 永不命中 | 不在本轮范围，待拍板后修复；B3 修完后需同步修正 DECISIONS.md D04（F4 遗留）
