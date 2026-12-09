# 当前会话状态（Session）

> **Agent**: Kimi Code CLI  
> **日期**: 2026-12-08  
> **任务**: reviews/fix_list.md 批量修复（A1 B1 B2 C3 C4 C5 D1-3 E1-3 F1-5）  

## 本次会话目标

1. ✅ 16 条程序性错误全部修复（3 个并行子 agent：后端/渲染/编辑器、TUI、CLI/文档）
2. ✅ 用户拍板：电话号码 TUI/Web 隐藏、PDF 显示（反向对齐，新增 DECISIONS.md D10）；E2 死代码直接删除
3. ✅ 新增 13 个用例（含 Textual pilot 实测单击恰好 1 次发射、Esc 返回），8 文件 79 用例全绿；PDF 导出冒烟通过
4. ⏸ B3/B4 不在范围未动，D04 文档修正待 B3（已记入 need_improve.md 未来可选增强）

### 上一轮（同日）

1. ✅ `Contact.id` 可选化（`Optional[int] = None` 移至字段末尾）
2. ✅ `init_schema()` 迁移拆分为"每版本一个函数 + `MIGRATIONS` 注册表"

### 更早（同日）

1. ✅ 删除 `database.py` 中无调用方的 legacy `get_connection()`
2. ✅ `main.py --init-db` 增加 `--force` 保护：表非空时拒绝清空，且清空后重置 `sqlite_sequence`
3. ✅ 新增 `tests/test_main_init_db.py`（3 个用例）
4. ✅ 容器 venv 迁移到 `.venv-container/`（host 的 `.venv` 与容器隔离），约定记录于 `AGENTS.md`

## 当前工作上下文

- **主分支**: `main`
- **数据库**: `cv_data/resume.db`（已初始化含 seed 数据）
- **Python**: 3.13
- **关键依赖**: Textual 8.2.8, Flask, PyMuPDF 2.2（实装版本，文档只写大版本）

## 代码位置速查

| 功能 | 文件 |
|---|---|
| TUI 主应用 | `cv_app/app.py` |
| PDF 导出 | `cv_app/pdf_exporter.py` |
| Web 查看器 | `cv_app/web_viewer.py` |
| Web 编辑器 | `cv_app/web_editor.py` |
| 数据库 | `cv_app/database.py` |
| 文本工具（标题去重） | `cv_app/text_utils.py` |
| HTML 模板 | `cv_app/templates/` |
| 详情页组件 | `cv_app/widgets/detail_view.py` |
| 工作经历面板 | `cv_app/widgets/experience_panel.py` |
| 其他信息面板 | `cv_app/widgets/other_panel.py` |
| 测试脚本 | `tests/`（8 文件 79 个用例，含 `test_clickable_table.py` TUI pilot 测试） |

## 上一次讨论内容

- fix_list 16 条修复完成，关键改法：D1 用"子类预移光标、父类补发恰好 1 次"方案（不调 super 不手动 post）；B2 抽出 `text_utils.strip_duplicate_heading` 两端共享；C4 TABLE_SCHEMAS 加 `options` 键渲染 `<select>`
- 新增决策 D10：电话 TUI/Web 隐藏（防爬虫），PDF 显示
- A2/A3/A4/C1/C2 为 fix_list 中已拍板/已修复项，本轮未动
- 测试总数：79 个用例全部通过

## 待确认事项

- [ ] Web Viewer 是否做移动端响应式适配

## 命令备忘

```bash
# TUI 模式
python main.py

# Web 查看器
python main.py --web --port 8080

# Web 编辑器
python main.py --edit --port 5000

# PDF 导出
python main.py --pdf resume.pdf

# TUI 浏览器模式
python main.py --tui-web --port 8000

# 初始化数据库（表非空时需 --force 确认覆盖）
python main.py --init-db [--force]

# AI 筛选测试
python tests/ai_screening_test.py
```

---

*本文件为动态文档，每次会话后更新。*
