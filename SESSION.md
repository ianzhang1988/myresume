# 当前会话状态（Session）

> **Agent**: Kimi Code CLI  
> **日期**: 2026-12-09  
> **任务**: AI 筛选可见内容策略设计（指南文档 + 变体功能设计）  

## 本次会话目标（下半场：设计讨论）

1. ✅ `docs/ai-screening-guide.md`：零风险有效做法指南（四层模型、断言式 Summary、禁用项）
2. ✅ 变体（variant）功能全套设计拍板：快照式（migration 2）、服务层 `variants.py` + CLI（agent 不直改数据库）、create/apply 两步、create 输出带指南指引、编辑器 diff 页 + 删除 + ?next= 精修、`/variant/<id>` 端点、`--pdf --variant`
3. ✅ 解析层拍板：P1+P3 合并修（模板拆 Summary/Skills 单栏）、P2 不改
4. ✅ 编辑器静态提示 + 写作指导按钮设计落档
5. ⏳ `--check-jd` 存废待拍板（最新提案：全删，机械价值收编为 variant apply 内置复验）
6. 全部设计细节见 `reviews/tmp_design_notes.md`（单一出处）

## 上半场：隐形文字功能下线（已完成）

1. ✅ 子 agent 网络调研简历 AI 筛选注入手法现状（核心来源：USENIX Sec'26 对 hireEZ 19.7 万份真实简历的测量）——结论：隐藏载体期望值由正转负（检出即拒信/拉黑信号；VDA 视觉-提取差异比对对一切隐藏载体原理性有效）
2. ✅ 用户拍板：走零风险敞口的可见内容策略，隐形文字功能整体下线
3. ✅ 删除 PDF 模板与 viewer.html 共 6 段隐藏 div；删 `tests/ai_screening_test.py`（格式兼容性用例移入 test_pdf_exporter）；隐形文字断言反转为"无隐藏载体"回归断言（HTML 无 color+font-size 隐藏 div、PDF 文本层无 <2pt span）
4. ✅ 文档：新增 D11、D04/D06 标记废弃；STANDARDS 安全红线改为禁止重新引入；testing-guidelines §3.4 改写；PROGRESS/need_improve/fix_list 同步；fix_list B3/B4 顺带消解
5. ✅ resume.pdf 重新生成（验证无 <2pt span、无隐形关键词）；100 用例全绿 ~15s

### 上一轮（2026-12-09 同日）

1. ✅ 测试改进 29 条行动清单全量（见 need_improve.md 已完成第 2 条）

### 上一轮（2026-12-08）

1. ✅ fix_list 16 条修复（提交 368de66）；D10 电话 TUI/Web 隐藏决策
2. ✅ A2（category 两值，改文档）、A3（老库无 CHECK，接受现状）、A4（种子数据 GitHub 标错，已修）、C1/C2（编辑器 XSS，拍板接受现状——仅本人单机使用）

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
| 测试脚本 | `tests/`（10 文件 100 个用例，含 TUI pilot、CLI 分派、旧库升级、安全回归） |

## 上一次讨论内容

- 设计阶段基本闭环：变体功能 + 解析层修复 + 编辑器提示均已拍板落档
- fix_list 已全部处理完：16 条已修（12-08）+ A2 ✅ / A3 🟡 / A4 ✅ / B3/B4 ✅（消解）/ C1/C2 🟡
- 待补测清单清理：J1/J2、旧库 CHECK 两项随拍板作废（已标记）
- **测试套件当前 115 过 1 红**（check-jd 原型遗留，拍板后处理）
- 改动全部未提交 git

## 待确认事项

- [ ] `--check-jd` 存废（最新提案：全删 + 复验收编进 variant apply）
- [ ] 实施排期：变体功能 → 解析层 P1/P3 → 编辑器提示+按钮
- [ ] 改动是否提交 git
- [ ] host 侧 `.venv` 重建（`rm -rf .venv && uv sync`）是否已执行
- [ ] `reviews/design_decisions.md` 22 条是否过一遍或宣告关闭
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
```

---

*本文件为动态文档，每次会话后更新。*
