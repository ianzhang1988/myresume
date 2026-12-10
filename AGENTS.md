# AGENTS.md — Agent 工作指南

## agent限制
当前订阅最大支持4个子agent

## 运行环境（容器）

- 本项目的 agent 会话运行在**容器**中，系统 Python 为 3.13（`/usr/local/bin/python3`）。
- 项目目录 `/workspace/CV` 与宿主机（host）**共享挂载**：写进项目的文件 host 都可见。因此容器与 host 的虚拟环境必须分开，互不覆盖。
- **虚拟环境约定**：
  - `.venv/` — **host 专用**，容器内不可用（其 python 指向 host 路径），容器中不要动它
  - `.venv-container/` — **容器专用**（Python 3.13，已安装 `pyproject.toml` 全部依赖），已加入 `.gitignore`
- 容器中所有 Python 命令必须使用 `.venv-container` 的解释器，例如：

```bash
# 运行测试（conftest 自动把测试库放 /dev/shm tmpfs；容器 overlayfs fsync 要 ~81ms/次，
# 落盘会慢 5-8 倍，勿删 conftest 里的 _shm_dir 逻辑）
.venv-container/bin/python -m pytest -q

# 运行程序
.venv-container/bin/python main.py --init-db
.venv-container/bin/python main.py --web
```

- **依赖管理用 uv**（`pyproject.toml` + `uv.lock`，锁文件提交 git）：
  - 项目约定虚拟环境目录非默认的 `.venv`，容器内 uv 命令必须带 `UV_PROJECT_ENVIRONMENT=.venv-container`
  - host 直接用 `uv sync`（写入 `.venv`，host 是 Python 3.12，`requires-python = ">=3.12"` 两端兼容，uv.lock 通用）

```bash
# 容器中重建/同步环境（.venv-container 损坏或缺失时）
UV_PROJECT_ENVIRONMENT=.venv-container uv sync --python 3.13

# 新增依赖（自动更新 pyproject.toml 与 uv.lock）
UV_PROJECT_ENVIRONMENT=.venv-container uv add <pkg>          # 运行时依赖
UV_PROJECT_ENVIRONMENT=.venv-container uv add --group dev <pkg>  # 开发依赖
```

- 清华镜像已写入 `pyproject.toml` 的 `[[tool.uv.index]]`，uv 命令无需再手动指定 `-i`。
- 历史教训：项目根目录曾有一个 `.venv`，其 python 符号链接指向容器内不存在的 `/usr/bin/python3`（venv 不可跨环境复用）。**不要在容器中使用或修改 `.venv/`**。

## 项目文档索引

- [README.md](README.md) — 项目目标与使用方式
- [PROJECT.md](PROJECT.md) — 架构总览
- [STANDARDS.md](STANDARDS.md) — 编码规范与工作约定
- [need_improve.md](need_improve.md) — 待改进项与改进流程要求
- [SESSION.md](SESSION.md) — 当前会话上下文（每次会话后更新）
- [docs/testing-guidelines.md](docs/testing-guidelines.md) — 测试编写指导原则（写/改测试前必读）
- [docs/ai-screening-guide.md](docs/ai-screening-guide.md) — AI 筛选应对指南（零风险有效做法；编辑器「写作指导」入口的数据源）
