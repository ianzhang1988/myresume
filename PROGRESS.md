# 进度看板（Progress）

## 当前阶段：v1.0 功能完备 / 优化迭代期

## ✅ 最近完成（已完成）

| 日期 | 事项 | 影响 |
|---|---|---|
| - | PDF 导出重构：fpdf2 → PyMuPDF Story API | 解决中文跨页乱码，删除 32MB 字体 |
| - | Contact 解耦：新增 `category` 字段（`main`/`link`/`name`） | 三端渲染统一，支持姓名高亮 |
| - | Web Editor 支持 `category` 编辑 | 编辑器与数据模型一致 |
| - | `--tui-web` 参数支持 | textual serve 浏览器模式 |
| - | TUI 详情页滚动修复 | `VerticalScroll` + `height/width: 1fr` |
| - | Back 按钮优化 | `Button("←")` + `Horizontal` 左右分栏，高度 1 行 |
| - | 主页布局 2:2:1 | Contact+Intro : Experience : Other = 2:2:1 |
| - | Summary Markdown 统一支持 | TUI 双 Markdown 区域，Web/PDF 统一渲染 |
| - | 去掉 TUI "单击行查看详情" 提示 | 节省空间 |
| - | 简历隐形文字（分散注入+零宽空格） | 应对现代 LLM 对齐检测 |
| - | 测试脚本精简 | `tests/ai_screening_test.py` 基础验证 |
| - | Seed 数据含 Markdown | summary 字段含粗体、列表 |
| - | 创建项目文档体系 | PROJECT, STANDARDS, PROGRESS, DECISIONS, SESSION |
| - | pytest 单元测试覆盖 | database / models / pdf_exporter / web_editor / web_viewer / clickable_table / main_init_db（79 个用例） |
| - | Web Editor Markdown 实时预览 | 前端 sanitizeHtml + 工具栏 |
| - | 目录结构优化 | templates/ 提取、docs/ 归档、init_db.py 合并到 main.py |

## 🔄 进行中

- （当前无）

## 📋 TODO（待办）

### 高优先级
- [x] 添加 pytest 单元测试覆盖 database.py、pdf_exporter.py ✅
- [ ] 为 Web Viewer 添加响应式 CSS（当前为固定两栏布局）
- [ ] PDF 导出支持自定义 CSS 主题
- [ ] TUI DataTable 支持按列排序

### 中优先级
- [ ] 多语言简历支持（中英文切换）
- [ ] 导出 JSON / YAML 格式简历
- [x] Web Editor 添加 Markdown 预览 ✅
- [ ] 数据变更 WebSocket 实时同步到 TUI

### 低优先级 / 实验性
- [ ] 视觉回归测试（PDF 像素对比）
- [ ] AI 简历评分系统（本地 LLM）
- [ ] 一键投递（生成邮件 + 附件 PDF）

## 🐛 已知问题

| 问题 | 影响 | 优先级 | 备注 |
|---|---|---|---|
| TUI DataTable 单元格不支持 Markdown 渲染 | 列表中显示原始 `**粗体**` 语法 | 低 | Textual 限制，无法解决 |
| 隐形文字位置约 73.7%，未严格在文档末尾 | 部分 ATS 可能扫描文档尾部 | 低 | 已分散注入多段，风险可控 |
| PyMuPDF Story API CSS 支持有限 | 不能用 flexbox，只能用 table 两栏 | 低 | PDF 输出正常 |
| 当前环境 Chromium/Playwright 不可用 | 无法做 Web 截图 / 打印 PDF | 低 | 依赖系统库缺失 |


## 🎯 下一冲刺目标（建议）

1. 补充 pytest 单元测试（覆盖 database.py CRUD + pdf_exporter HTML 生成）
2. Web Viewer 响应式适配移动端
3. 清理废弃的 `context.md`
