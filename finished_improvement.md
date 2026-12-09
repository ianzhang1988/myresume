# 已完成改进项归档

> 从 `need_improve.md` 迁移的历史完成条目（该文件仅保留最近三条）。

## 2026-12-08

1. `database.py` | `get_connection()` 无连接池且已成无调用方的 legacy 死代码 | ✅ 已删除该函数；连接池按原结论留待未来并发需求出现时再评估
1. `database.py` | 所有 `get_*` 函数异常时 `conn.close()` 不执行 | ✅ 经核实已在前期重构中修复：全部改用 `get_db()` 上下文管理器（try/finally 保证关闭），含 `web_editor.py`
1. `models.py` | `Contact.id` 为必填字段且无默认值，但数据库表使用 `AUTOINCREMENT` | ✅ 改为 `id: Optional[int] = None` 并移至字段末尾（dataclass 默认值字段须后置；全部构造点为关键字传参，无影响）；新增用例验证缺省构造（2026-12-08）
