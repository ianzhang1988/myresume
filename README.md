# CV Textual Viewer

基于 Python 的简历展示与编辑工具，支持**四端输出**。数据与程序完全解耦，简历数据存放在 SQLite 中，换数据只需编辑数据库。

## 技术栈

Python 3.13, Textual 8.x, Flask, PyMuPDF 2.x, markdown, SQLite3, Jinja2

## 项目结构

```
CV/
├── cv_app/               # 主程序包
│   ├── app.py            # Textual 主应用 + CSS 布局
│   ├── database.py       # SQLite schema + DAO
│   ├── models.py         # 数据模型 (dataclass)
│   ├── pdf_exporter.py   # PDF 导出器 (PyMuPDF Story API)
│   ├── web_editor.py     # Flask CRUD 编辑器
│   ├── web_viewer.py     # Flask 只读查看器
│   ├── templates/        # HTML 模板（Web 端）
│   │   ├── editor_index.html
│   │   ├── editor_edit.html
│   │   └── viewer.html
│   └── widgets/          # UI 组件
│       ├── contact_panel.py
│       ├── intro_panel.py
│       ├── experience_panel.py
│       ├── other_panel.py
│       ├── detail_view.py
│       └── clickable_table.py
├── cv_data/              # 数据库目录 (gitignored)
│   └── resume.db
├── docs/                 # 过程文档
│   └── testing-guidelines.md
├── tests/                # pytest 测试套件
├── main.py               # CLI 入口
├── pyproject.toml        # 依赖描述（uv 管理）
├── uv.lock               # 依赖锁定文件
└── README.md
```

## 快速开始

```bash
# 1. 安装依赖（需要 uv：https://docs.astral.sh/uv/）
uv sync

# 2. 初始化数据库（表非空时需加 --force 确认覆盖）
python main.py --init-db

# 3. 各模式启动
python main.py                          # TUI 浏览
python main.py --tui-web                # TUI 浏览器模式
python main.py --web --port 8080        # Web 只读浏览
python main.py --edit --port 5000       # Web 在线编辑
python main.py --pdf resume.pdf         # 导出 PDF（简述版）
python main.py --pdf resume.pdf --full-detail  # 导出 PDF（完整版）
```

## 使用方式

### TUI 浏览

```bash
python main.py
```

- 界面分为三部分，垂直占比 **2:2:1**
  - 上部（2fr）：联系方式 + 基础介绍/技能介绍（左右分栏）
  - 中部（2fr）：工作经历列表，单击条目查看详细 Markdown，按 `← Back` 返回
  - 下部（1fr）：其他信息列表，同样支持点击查看详情

### TUI 浏览器模式

```bash
python main.py --tui-web --port 8000
```

通过浏览器访问 TUI 界面（`textual serve` 通过 WebSocket 推送终端画面），适合远程演示。

### Web 只读浏览

```bash
python main.py --web
# 默认 http://127.0.0.1:8080

python main.py --web --host 0.0.0.0 --port 9000
```

浏览器中以网页形式展示简历，点击工作经历/其他信息条目可展开查看详细 Markdown 内容。顶部提供「简略版（仅摘要）」与「详细版（含全部详情）」PDF 下载链接（对应 `/pdf` 与 `/pdf?detail=1`，变体页 `/variant/<id>` 下载对应变体快照）。

### Web 在线编辑

```bash
python main.py --edit
# 默认 http://127.0.0.1:5000

python main.py --edit --host 0.0.0.0 --port 8080
```

浏览器打开后可直接增删改查所有简历数据，修改即时保存到 SQLite。

```bash
python main.py --web --edit   # 双开：编辑器 :5000 + 查看器 :8080，边改边看最终效果
```

双开时两个端口固定（--port 有歧义会报错）；Ctrl+C 同时停止两者。

### 导出 PDF

```bash
# 默认导出：联系方式 + 简介 + 列表主题与简述
python main.py --pdf resume.pdf

# 完整导出：同时包含所有详细 Markdown 内容
python main.py --pdf resume.pdf --full-detail
```

使用 PyMuPDF Story API 将 HTML 渲染为 A4 PDF，中文支持完善。

## 部署到其他 Linux（自包含包）

`packaging/build.sh` 把应用打成**零依赖**的自包含 tar 包：内嵌 Astral standalone Python（解释器 + 全部依赖随包携带，目标机无需 Python、无需联网、无需编译）。**环境层与应用层独立构建**——环境层（Python + 依赖）极少变化，应用层（代码 + 数据库快照）随时快出：

```bash
./packaging/build.sh env    # 环境层：standalone Python + 锁定依赖（慢 ~1min；仅依赖/版本/架构变化时跑）
./packaging/build.sh app    # 应用层：cv-update 更新包（快 ~5s；页面改完简历后随时跑）
./packaging/build.sh        # 默认 full = app + 全量包（发版/首次部署用）
```

| 产物 | 用途 |
|---|---|
| `cv-bundle-<arch>-<日期>.tar.gz` | 全量包（~110MB），首次部署 |
| `cv-update-<arch>-<日期>.tar.gz` | 应用代码 + 数据库快照（~72K），日常更新 |

构建时的数据库快照用 SQLite online backup API 导出（编辑器进程开着、有未 checkpoint 的 WAL 也不会丢数据）。部署模型是**单向推送**：开发机是唯一编辑源，目标机 = 开发机的镜像。

首次部署（目标机只需 glibc Linux、架构匹配）：

```bash
tar xf cv-bundle-x86_64-*.tar.gz && cd cv-bundle
./run.sh --web --edit --host 0.0.0.0     # 查看器 8080 + 编辑器 5000
```

日常更新（默认 all = 代码 + 数据库全更新；事务语义：全部备份 → 应用 → 冒烟，任一步失败自动回滚，成功后只保留最近 3 份备份）：

```bash
./update.sh cv-update-x86_64-*.tar.gz            # 全部更新（默认）
./update.sh cv-update-x86_64-*.tar.gz app        # 只更代码，不碰 app/cv_data/
./update.sh cv-update-x86_64-*.tar.gz db         # 只同步数据库
```

加入 systemd 服务（崩溃自动重启 + 开机自启，生产环境推荐）：

```bash
tar xf cv-bundle-x86_64-*.tar.gz && cd cv-bundle
sudo ./install-service.sh        # 生成 unit、enable --now；uninstall 参数可卸载
journalctl -u cv-viewer -f       # 跟踪日志
```

`install-service.sh` 会按包实际解压路径生成 `/etc/systemd/system/cv-viewer.service`（模板在 `packaging/cv-viewer.service`，`Restart=always` + 重启风暴保护），之后日常更新代码只需 `./update.sh <更新包> && sudo systemctl restart cv-viewer`。

可选环境变量：`ARCH`（默认取本机）、`PIP_INDEX`（默认清华源）、`PBS_TARBALL`（本地预下载的 standalone python 包，离线/跨架构构建用）、`UV_PYTHON_INSTALL_MIRROR`（PBS 下载镜像）、`INCLUDE_DB=0`（更新包不含数据库快照，仅代码）。包内不含 pymupdf 的版面分析/LLM 周边依赖（onnxruntime/numpy 等，`pyproject.toml` 里 `override-dependencies` 裁剪，本项目只用 fitz 核心）。

## 数据表说明

| 表名 | 说明 |
|------|------|
| `contact` | 联系方式（邮箱、电话、GitHub 等），含 `category` 字段控制渲染方式：`main`（联系方式，纯文本）、`link`（可点击链接）。姓名的大号渲染由 `type == "Name"` 判断，与 `category` 无关 |
| `intro` | 简介（`basic` 基础介绍 / `skills` 技能介绍），支持 Markdown |
| `experience` | 工作经历（时间、公司、职位、简述、详细 Markdown） |
| `other_info` | 其他信息（标题、简述、详细 Markdown） |

## 更多文档

- [PROJECT.md](PROJECT.md) — 项目总览与架构
- [STANDARDS.md](STANDARDS.md) — 编码规范与工作约定
- [PROGRESS.md](PROGRESS.md) — 当前进度与 TODO
- [DECISIONS.md](DECISIONS.md) — 关键架构决策记录
- [SESSION.md](SESSION.md) — 当前会话上下文
- [docs/testing-guidelines.md](docs/testing-guidelines.md) — 测试指南
