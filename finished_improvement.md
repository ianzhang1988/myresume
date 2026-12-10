# 已完成改进项归档

> 从 `need_improve.md` 迁移的历史完成条目（该文件仅保留最近三条）。

## 2026-12-08

1. `main.py` `insert_sample_data()` | 无条件 `DELETE FROM` 清空所有表且不重置自增计数器 | ✅ 表非空时需 `--init-db --force` 确认覆盖，否则报错退出；清空后重置 `sqlite_sequence`；新增 `tests/test_main_init_db.py` 3 个用例
1. `database.py` | `get_connection()` 无连接池且已成无调用方的 legacy 死代码 | ✅ 已删除该函数；连接池按原结论留待未来并发需求出现时再评估
1. `database.py` | 所有 `get_*` 函数异常时 `conn.close()` 不执行 | ✅ 经核实已在前期重构中修复：全部改用 `get_db()` 上下文管理器（try/finally 保证关闭），含 `web_editor.py`
1. `models.py` | `Contact.id` 为必填字段且无默认值，但数据库表使用 `AUTOINCREMENT` | ✅ 改为 `id: Optional[int] = None` 并移至字段末尾（dataclass 默认值字段须后置；全部构造点为关键字传参，无影响）；新增用例验证缺省构造（2026-12-08）
1. `database.py` | `init_schema()` 内建表与迁移逻辑混在同一函数，且迁移仅支持单列追加 | ✅ 经核实 `schema_version` 版本追踪此前已存在；本次将迁移拆分为“每版本一个函数 + `MIGRATIONS` 注册表”结构，新增迁移只需写一个函数并注册一行；新增幂等性用例（2026-12-08）
1. `reviews/fix_list.md` A1/B1/B2/C3/C4/C5/D1-3/E1-3/F1-5（16 条程序性错误） | ✅ 全部修复：schema_version 单行读写（MAX+先删后插）；PDF 模板 autoescape；Web 端详情标题去重（新 `text_utils.py` 共享）；编辑器 number 列空串转 0/非整数拒存、category/section_type 改下拉、删死代码 DB_PATH；TUI 单击恰好发射 1 次 RowSelected（光标预移方案，pilot 实测）、详情页焦点交 Back 按钮修复 Esc；电话 TUI/Web 隐藏 PDF 显示（拍板反向对齐，新增 D10）；CLI 按 errno 区分端口占用/删死代码/`--pdf ""` 报错；文档失真 F1-F5 修正（D04 修正依赖未在范围的 B3，暂缓）。新增 13 用例（2026-12-08）
