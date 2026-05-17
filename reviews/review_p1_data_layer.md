## 数据层与模型设计审查

### 审查范围
- `cv_app/models.py` — 领域模型（dataclass）
- `cv_app/database.py` — DAO / 数据库访问层
- `init_db.py` — Schema 初始化与 Seed 数据脚本

---

### 亮点

- **模型定义纯粹、无展示层耦合**。`models.py` 仅包含 4 个 dataclass，没有导入任何 Web 框架（Flask/FastAPI/Django）或 TUI/Textual 组件，真正做到了"数据与展示完全解耦"。
- **Schema 约束完整**。`database.py` 中 `CHECK` 约束（如 `category IN ('main', 'link')`、`section_type IN ('basic', 'skills')`）在数据库层面保证了数据合法性。
- **零侵入式字段命名**。`detail_markdown` 字段虽然暗示内容格式，但命名本身是中立的，没有绑定具体渲染引擎，属于可接受的范围。
- **Seed 脚本职责单一**。`init_db.py` 作为独立可执行脚本，只负责建表与灌入示例数据，不对运行中的业务代码产生副作用。
- **排序字段统一**。所有表均包含 `sort_order INTEGER NOT NULL DEFAULT 0`，为后续前端/TUI 按固定顺序展示提供了统一依据。

---

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 中 | `database.py:10-12` | `get_connection()` 无连接池，且每次调用创建全新连接 | 在单线程 TUI/Web 场景下 SQLite 开销低可接受；若未来并发增加，建议引入连接复用或 `functools.lru_cache` 单例 |
| 中 | `database.py:28-67` | `init_schema()` 内建表与迁移逻辑混在同一函数，且迁移仅支持单列追加 | 将迁移脚本按版本号拆分（如 `migrations/001_init.sql`、`002_add_category.sql`），并增加 `schema_version` 用户表做版本追踪 |
| 中 | `database.py:70-103` | 所有 `get_*` 函数打开连接后，若执行抛出异常则 `conn.close()` 不会被执行 | 统一使用 `try: ... finally: conn.close()` 或封装上下文管理器 `with get_connection() as conn:` |
| 低 | `models.py:7` | `Contact.id` 为必填字段且无默认值，但数据库表使用 `AUTOINCREMENT` | 改为 `id: int = 0` 或 `id: Optional[int] = None`，便于后续扩展写入 DAO 时构造待插入对象 |
| 低 | `init_db.py:61-62` | `insert_sample_data()` 使用 `DELETE FROM` 无条件清空所有表，不重置自增计数器 | 如需保持 ID 稳定，改用 `DELETE FROM table; DELETE FROM sqlite_sequence WHERE name='table';`；或增加 `--force` 参数避免误删生产数据 |
| 低 | `database.py:63-65` | 迁移逻辑在 `ALTER TABLE` 后仅提交一次，没有日志记录 | 增加简单的 `print()` 或 `logging.info()` 记录已执行的迁移步骤，便于排查 |
| 低 | `init_db.py:56-87` | `insert_sample_data()` 中四个 `elif` 分支与 `SAMPLE_DATA` 字典高度重复 | 使用表名到字段列表的映射字典循环插入，减少样板代码 |

---

### 建议

1. **统一连接生命周期管理**。建议将 `get_connection()` 封装为上下文管理器：
   ```python
   from contextlib import contextmanager

   @contextmanager
   def get_connection():
       conn = sqlite3.connect(DB_PATH)
       conn.row_factory = sqlite3.Row
       try:
           yield conn
       finally:
           conn.close()
   ```
   这样所有 DAO 函数都可以写成 `with get_connection() as conn:`，彻底避免连接泄漏。

2. **为 dataclass 添加 `__post_init__` 或 frozen 选项**。当前模型为可变对象，若希望数据层返回的实例在传递过程中不被意外修改，可将 `@dataclass` 改为 `@dataclass(frozen=True)`。不过这需要评估后续是否有修改 `sort_order` 等需求。

3. **引入最小化迁移机制**。当前项目规模下，单文件迁移尚可维护；但一旦表结构变更超过 2-3 次，建议引入简单的版本号表：
   ```sql
   CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT);
   ```
   每次启动时按顺序执行未应用的迁移脚本。

4. **DAO 层补全异常转换**。目前所有 DAO 函数直接抛出 `sqlite3.Error`，上层需要感知底层数据库类型。建议在 DAO 层捕获后包装为自定义 `DatabaseError`，进一步隔离数据层与业务层。

---

### 结论

"数据与展示完全解耦" **已真正落地**。`models.py`、`database.py`、`init_db.py` 三个文件均不依赖任何展示层框架；模型设计简洁、字段命名规范；DAO 函数职责清晰。主要改进空间在于**连接生命周期安全**（异常时泄漏风险）和**迁移策略的可扩展性**。
