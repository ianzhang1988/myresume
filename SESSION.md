# 当前会话状态（Session）

> **Agent**: Kimi Code CLI  
> **日期**: 2026-12-10  
> **任务**: 编辑页写作提示迭代 + experience 加职位字段  

## 本次会话（2026-12-26）

1. ✅ 部署打包方案调研：对比 wheelhouse / Astral standalone Python / PEX / PyInstaller / Docker，拍板 **Astral 自包含 tar**（依赖全 manylinux wheel 免编译；PBS 只提供可搬运解释器，打包脚本自己写；venv 有 pyvenv.cfg 绝对路径断链坑故依赖直装 standalone python 本体）
2. ✅ `packaging/build.sh`：uv 下 standalone python（可 PBS_TARBALL 离线/跨架构、UV_PYTHON_INSTALL_MIRROR 镜像）→ 移除 EXTERNALLY-MANAGED 标记（PEP 668，踩过）→ uv.lock 导出依赖装 site-packages → 摆 app/（cv_data 在 app 下零代码改动命中默认 DB 路径）→ env -i 冒烟（PDF+Web）→ 双产物：全量包 ~152MB + 更新包 ~68K（仅 app 代码）+ sha256；旋钮 ARCH/PYVER/PIP_INDEX（默认清华）/INCLUDE_DB
3. ✅ 包内命令：`run.sh`（参数透传启动）、`update.sh <更新包>`（备份→解包→保 cv_data→导入+PDF 冒烟→失败自动回滚）
4. ✅ 端到端实测：干净目录解包→PDF/Web 正常→update.sh 应用更新包后数据保留、备份无残留、服务可跑；.packaging/ 已 gitignore，README 加部署一节
5. ✅ 依赖裁剪：pymupdf 2.2 把 onnxruntime/numpy/networkx/psutil/tabulate/pymupdf4llm/pymupdf-layout 写死为硬依赖（项目只用 fitz 核心，隔离 venv 实测真实导出/Web 路径全通），pyproject `override-dependencies` 用 `sys_platform == 'never'` 移除（uv 文档推荐写法），uv.lock 重生成、.venv-container 同步卸载、175 测试全绿；包 152M→**109M**（388M→251M 解压），重打包冒烟通过。注：pymupdf 核心 wheel 自带 pymupdf4llm 兼容目录（944K），非多余 dist

## 本次会话（2026-12-10）

1. ✅ 写作提示排查：功能早已存在（`3fc3cf7`），用户看不到系 host 旧编辑器进程缓存模块级 `TABLE_SCHEMAS`，重启即恢复
2. ✅ 提示两轮迭代：`.hint` 字号 12→14px/色 #888→#555；单句升级为要点清单（hints 值改字符串列表 → `<ul class="hint">`，内容蒸馏自 ai-screening-guide.md）
3. ✅ experience 加 `position` 字段：迁移 3 + 全链路（模型/DAO/variants/编辑器/四端渲染 `时间 — 公司 · 职位`，空职位无分隔符）；真实库副本迁移实测通过，`main()` 启动自动迁移
4. ✅ 测试 155→156 全绿；文档同步（README/PROJECT/variant-workflow/need_improve）
5. 注意：生产库 resume.db 尚未实际迁移，下次任意 `main.py` 命令启动时自动升 v3，旧行职位为空可在编辑器补填
6. ✅ 编辑器 Markdown 预览修复+架构升级：修复 JS 预览列表混排 bug（`-`/`1.` 不互相关闭、缩进层级被 trim 抹掉；实测服务端 Python-Markdown 嵌套需 4 空格缩进）；随后按用户拍板改双层预览——本地 JS 即时渲染 + 防抖 500ms POST `/preview` 服务端权威渲染覆盖（token 防乱序、失败静默回落本地），新增 3 条 `/preview` 用例，159 全绿
8. ✅ `--web --edit` 双开：编辑器 daemon 线程 :5000 + 查看器主线程 :8080（Ctrl+C 同停）；双开时 --port 歧义报错 exit 1；新增 2 用例 + 容器内冒烟（双端口 200 + /preview 正常），163 全绿
9. ✅ 连接管理正规化（D12）：`get_db` 请求级连接（flask.g + register_teardown，Flask 官方模式）+ 每连接 WAL/busy_timeout；非请求路径维持每操作一连接；新增 4 用例，167 全绿；生产库已转 WAL（-wal/-shm 副文件正常）。测试提速根因查明：容器 overlayfs fsync 81ms/次
10. ✅ 测试提速落地（仅 tmpfs 方案）：conftest `_shm_dir()` 探测 /dev/shm 可写则测试库放 tmpfs、否则回落；167 用例 29.7s→5.7s；xdist/模板库方案按拍板不做；AGENTS.md 加注勿删
11. ✅ Web 端空 detail 不渲染折叠箭头：viewer.html 按 `detail_html | trim` 判空——空则无 onclick/箭头/detail div，header 加 `.static`（cursor 还原）；锚点契约用例改只统计有 detail 的行，新增空 detail 无箭头用例；168 全绿
12. ✅ 已提交 7 个主题 commit（06fa6e1~ba06047，hunk 级拆分，逐提交验证全绿可 bisect），工作区已干净
13. ✅ Web 端 PDF 下载链接（简略版 `/pdf` + 详细版 `/pdf?detail=1` + 变体 `/variant/<id>/pdf`）：pdf_exporter 抽 `_build_story` + 新增 `render_pdf_bytes`（BytesIO 内存导出），viewer 顶部加下载栏；新增 6 用例；need_improve 待改进清空
14. ✅ 修复详细版 PDF 截断 bug：`.item-detail` 的 `padding: 6pt 8pt` 触发 MuPDF Story 跨页 bug（带 padding 盒子跨页提前 `more=False`，真实库 4 段经历只出 2 页丢 3 段）；去掉 padding 保留灰底/圆角/margin，CSS 加注释防回归，新增长详情跨页回归用例；175 全绿
7. ✅ variant CLI 可读性：裸 `variant` 从 argparse 一句 usage 改为打印 agent 快速上手（五步闭环 + changes.json 骨架 + 手册单一出处指针）并 exit 1；`variant --help` epilog 同步；新增 2 用例，161 全绿。副带效果：该次实跑触发 main() 自动迁移，生产库 resume.db 已升 v3

## 上一轮（2026-12-09，前置 64601f3）

## 本次会话目标（收尾队列，前置 64601f3）

1. ✅ 解析层 P1+P3：PDF 模板 + viewer.html 拆 `Summary`/`Skills` 单栏两区块（弃双栏 table/grid）；resume.pdf 重生，文本层实证标题可提取
2. ✅ 编辑器静态提示：TABLE_SCHEMAS `hints` 键（intro 按 section_type JS 切换）+ `<small class="hint">` 渲染
3. ✅ 写作指导按钮：`/guide` 路由渲染 docs/ai-screening-guide.md + 主页/编辑页页头按钮
4. ✅ 测试 147 → 154 全绿；编辑器冒烟通过（hint/guide/nav）
5. 教训：冒烟时发现上一轮残留的编辑器进程占端口（老代码+新模板 BuildError）——冒烟用新端口并确认进程清理

## 全项目待办状态

- 变体功能：✅ 三步完工（87b5268 / 1e881d6 / 64601f3）
- 解析层 P1/P3：✅ 本次
- 编辑器提示 + 指导按钮：✅ 本次
- **用户作业**：把真实工作经历填进 master 库（仍是 seed 数据），填完由 agent 起草断言式自我介绍

## 上一轮：变体第 3 步（编辑器审查面）

1. ✅ `GET /variants` 列表（名称/公司/岗位/时间/改动条数 + 对比/删除）+ 空态 CLI 引导
2. ✅ `GET /variants/<id>/diff`：改动（旧值/新值并排）/ 新增 / 缺失三区 + JD 原文折叠 + 每行「编辑」带 ?next=
3. ✅ `POST /variants/<id>/delete`；编辑器主页 nav 加「变体管理」
4. ✅ `?next=` 精修回路：edit/save 支持保存后回跳，`_safe_next` 防 open redirect（只收 / 开头非 //）
5. ✅ 测试 134 → 147 全绿；真实库浏览器冒烟（列表→diff→编辑带 next→删除）通过

## 变体功能全貌（三步完工）

- 第 1 步：migration 2 + `variants.py` 服务层 + 编辑器 master 过滤 + 启动自动迁移
- 第 2 步：CLI variant create/apply/list/delete/show + `--pdf --variant` + `/variant/<id>` 端点 + `docs/variant-workflow.md`
- 第 3 步：编辑器审查面（本步）

## 上一轮：变体第 2 步（出口层）

1. ✅ Web 查看器 `GET /variant/<id>`（复用模板 + 顶部横幅，未知 id 404；`/` 永远 master）
2. ✅ `export_pdf`/`_prepare_html` 透传 variant_id；CLI `--pdf out.pdf --variant <name>`
3. ✅ CLI `variant` 子命令组：create / apply / list / delete / **show**
4. ✅ 指导链闭环（用户拍板增补）：`variant show` 提供 origin_row_id 寻址；
   新建 `docs/variant-workflow.md`（changes.json schema + 五步工作流，单一出处）；
   create 输出 = show 指引 + 两份必读文档路径 + schema 骨架 + apply 模板
5. ✅ 测试 118 → 134 全绿（CLI 哨兵 10 例、viewer 变体端点 3 例、PDF 变体 HTML 1 例、
   get_variant_rows 1 例、show/文档输出契约）；真实库端到端冒烟通过（建→show→apply→PDF→删）

## 上一轮：变体第 1 步（数据层 + 服务层）

1. ✅ migration 2：`variant` 表 + 三表加 `variant_id`/`origin_row_id`（基础建表脚本同步最新，旧库走 MIGRATIONS 升级）
2. ✅ 三个 getter 加 `variant_id=None` 参数（默认 `WHERE variant_id IS NULL`，现有调用方零改动）
3. ✅ 新建 `cv_app/variants.py` 服务层：`create_variant` / `apply_changes`（含关键词复验、单事务回滚、幂等）/ `delete_variant` / `get_variant` / `list_variants` / `get_diff`
4. ✅ 编辑器主页 master 过滤（与 migration 同批）
5. ✅ **计划外必要修复**：`main()` 启动时无条件 `init_schema()`（自动迁移）——否则真实旧库上 getter 的 `WHERE variant_id IS NULL` 会直接报错；`init_schema` 内部自建父目录；真实库已迁移至 v2（备份 /tmp/resume.db.bak）
6. ✅ 测试 100 → 118 全绿：新增 test_variants.py 15 例；test_database.py 版本断言改为 `max(MIGRATIONS)` 版本无关化；test_main_cli.py 加 autouse 哨兵（防 main() 自动迁移触碰真实库）

## 上一轮：设计讨论（已全部拍板落档）

1. ✅ `docs/ai-screening-guide.md`：零风险有效做法指南（四层模型、断言式 Summary、禁用项）
2. ✅ 变体（variant）功能全套设计拍板：快照式（migration 2）、服务层 `variants.py` + CLI（agent 不直改数据库）、create/apply 两步、create 输出带指南指引、编辑器 diff 页 + 删除 + ?next= 精修、`/variant/<id>` 端点、`--pdf --variant`
3. ✅ 解析层拍板：P1+P3 合并修（模板拆 Summary/Skills 单栏）、P2 不改
4. ✅ 编辑器静态提示 + 写作指导按钮设计落档
5. ✅ `--check-jd` 已全删（机械价值收编为 variant apply 内置关键词复验，本次已实现）
6. 全部设计细节见 `reviews/tmp_design_notes.md`（单一出处）

## 设计讨论细节（上一轮）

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

- **主分支**: `master`（git 实际分支；此前误记 main）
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
| 变体服务层 | `cv_app/variants.py` |
| 文本工具（标题去重） | `cv_app/text_utils.py` |
| HTML 模板 | `cv_app/templates/` |
| 详情页组件 | `cv_app/widgets/detail_view.py` |
| 工作经历面板 | `cv_app/widgets/experience_panel.py` |
| 其他信息面板 | `cv_app/widgets/other_panel.py` |
| 测试脚本 | `tests/`（11 文件 118 个用例，含 TUI pilot、CLI 分派、旧库升级、变体服务层、安全回归） |

## 上一次讨论内容

- 全部实施队列完工：变体三步 + 解析层 P1/P3 + 编辑器提示/指导按钮，154 全绿
- 设计笔记 §四未决事项清零；下一步主线是用户填真实经历 + 按 JD 做首个真实变体

## 待确认事项

- [ ] 收尾队列改动是否提交 git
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

# 变体管理（agent 工作流，详见 docs/variant-workflow.md）
python main.py variant create --name 公司-岗位 --company X --role Y --jd-file jd.txt
python main.py variant show 公司-岗位
python main.py variant apply 公司-岗位 changes.json
python main.py variant list / delete 公司-岗位
python main.py --pdf out.pdf --variant 公司-岗位

# 初始化数据库（表非空时需 --force 确认覆盖）
python main.py --init-db [--force]
```

---

*本文件为动态文档，每次会话后更新。*
