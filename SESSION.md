# 当前会话状态（Session）

> **Agent**: Kimi Code CLI  
> **日期**: 2026-04-26  
> **任务**: 目录结构优化 + 文档同步  

## 本次会话目标

1. ✅ 目录结构优化：`cv_app/templates/` 提取、 `docs/` 归档、`init_db.py` 合并到 `main.py --init-db`
2. ✅ 根目录 Markdown 文件同步更新

## 当前工作上下文

- **主分支**: `main`
- **数据库**: `cv_data/resume.db`（已初始化含 seed 数据）
- **Python**: 3.13
- **关键依赖**: Textual 8.2.4, Flask, PyMuPDF 1.27.2

## 代码位置速查

| 功能 | 文件 |
|---|---|
| TUI 主应用 | `cv_app/app.py` |
| PDF 导出 | `cv_app/pdf_exporter.py` |
| Web 查看器 | `cv_app/web_viewer.py` |
| Web 编辑器 | `cv_app/web_editor.py` |
| 数据库 | `cv_app/database.py` |
| HTML 模板 | `cv_app/templates/` |
| 详情页组件 | `cv_app/widgets/detail_view.py` |
| 工作经历面板 | `cv_app/widgets/experience_panel.py` |
| 其他信息面板 | `cv_app/widgets/other_panel.py` |
| 测试脚本 | `tests/`（61 个用例） |

## 上一次讨论内容

- 目录结构优化已完成：模板外置、文档归档、CLI 入口统一
- 全部 61 个 pytest 测试通过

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

# 初始化数据库
python main.py --init-db

# AI 筛选测试
python tests/ai_screening_test.py
```

---

*本文件为动态文档，每次会话后更新。*
