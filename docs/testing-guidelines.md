# 测试编写指导原则（本项目专用）

> 来源：改编自 2026-11 对主流项目测试实践（vLLM 贡献政策、agentic coding 工作流、AI 生成代码维护性实证研究）的调查整理，已按本项目（本地简历工具，无 LLM 调用链）裁剪。
> 定位：测试编写的取舍依据。项目无关的废话不写，功能级验收交给各功能的计划文档与人工评审。
> 执行要求：**写/改测试前必读本文档**；断言形态以本文档为准（既有测试文件风格不一定合规）；提交前按 §4 质检清单逐条自查，交付时说明每个用例拦住什么 bug。

## 1. 本项目的测试分层

本项目是纯本地简历工具（SQLite + Flask + PyMuPDF + Textual），调用链中**没有 LLM**，因此没有 evals 层，全部是确定性测试：

| 层 | 测什么 | 断言形态 | 现状 |
|---|---|---|---|
| 纯单元 | `models.py` dataclass、`_strip_duplicate_heading`、schema 版本迁移 | 精确断言，不碰 DB | `test_models.py`、`test_pdf_exporter.py`、`test_database.py` |
| DB/路由集成 | `temp_db` fixture 隔离 + Flask `test_client` 的 CRUD | 行为与 DB 状态断言 | `test_web_editor.py`、`test_web_viewer.py`、`test_main_init_db.py` |
| 输出契约 | PDF/Web HTML 结构、真实 PDF 文本层、无隐藏载体回归断言 | 结构/属性断言 | `test_pdf_exporter.py`、`test_web_viewer.py` |
| TUI | `App.run_test()` + Pilot 点击/按键交互 | 行为断言（切换器状态、消息次数） | `test_clickable_table.py`、`test_tui_app.py`（同步函数内 `asyncio.run()` 包装，不依赖 pytest-asyncio） |
| CLI | argparse 分派、exit code、端口/参数传递 | 哨兵 monkeypatch + `SystemExit` 断言，不起真 server | `test_main_cli.py` |

原则：**断言强度必须匹配契约的稳定性**。本项目所有输出都是确定性的，可以用精确断言——但只用于稳定契约（见 §2.1）。

## 2. 核心指导原则

### 2.1 文案不是契约，行为才是

给提示语写精确字符串断言，代码换个措辞测试就红；放松成子串匹配，再变又红；最后测试被注释掉——**锁定易变的东西既制造维护成本，又导致测试被删，等于双重浪费**。

本项目可以锁的：
- **DB 状态变化**：行存在/删除、`sort_order` 排序、`schema_version` 值、`sqlite_sequence` 重置；
- **机器消费的格式**：Web/PDF 的 HTML 结构、PDF 文本层可提取性（AI/ATS 提取依赖它，属稳定契约）。

本项目不锁的（易变面）：
- flash 消息措辞（"保存成功" vs "已保存"）；
- CSS 细节（颜色值、字号、间距）。

措辞类断言每个路由/界面至多留一个，且优先保留安全关键的（如 `--init-db --force` 的覆盖警告）。文案回归靠文档对照人工验收，不靠测试逐字锁定。

### 2.2 测「留下了什么」，不测「中间长什么样」

断言系统的最终状态，不对中间步骤的呈现过度断言。

例：delete 路由的测试应断言「删除后表里无此行」，而非「页面输出了删除提示」；`save` 测试断言「DB 中字段值等于提交值」，而非「重定向到了首页」。

### 2.3 测试是代码，低价值测试是负资产

- vLLM 贡献政策明文禁止「低价值忙碌工作提交」，要求人对每行负责；
- 实证研究（arXiv 2605.06464）：AI 初始 PR 附带的测试「经常不足且评审后频繁返工」，约 1/10 的生成方法最终在评审中删除——审查与维护认知负担是真实成本；
- 推论：测试数量不追求分支全覆盖，追求「回归时能拦住」。每个测试要能回答「它拦住什么 bug」。

### 2.4 回归用例优先

从真实 bug 出发补测试，而不是从「还能想到什么分支」出发扩充。

本项目的正面先例：`--init-db` 拒绝非空表、`sqlite_sequence` 重置、端口占用友好提示——均源自真实踩坑，各自对应一个回归测试。

### 2.5 套件要快

全套件目标 2 分钟内跑完（当前 100 个用例约 15 秒）。慢套件会被绕开，等于没有。若某测试需要秒级以上（如真实 PDF 渲染），先考虑能否用 HTML 层断言替代。

## 3. 本项目硬性约定

### 3.1 数据库隔离红线

**任何触碰 DB 的测试必须声明 `temp_db` fixture；绝不读写 `cv_data/resume.db`。**

历史教训：`ai_screening_test.py` 曾未声明 fixture 直连生产库，`web_editor.py` 的 `DB_PATH` 死代码曾导致 monkeypatch 遗漏风险。新增模块若引入自己的 `DB_PATH`，必须同步更新 `conftest.py` 的 monkeypatch。

### 3.2 禁止硬编码 seed ID

seed 数据的插入顺序不是契约。测试需要定位某行时，通过查询获取实际 ID（沿用 `test_web_editor.py` 中 `_get_contact_id()` helper 的先例），不写死 `id=2`、`id=3`。

### 3.3 可单跑、可乱序

每个测试自建数据、自清理，不依赖其他测试的执行结果。测试 B 假设测试 A 建了数据是最常见的生成失败模式。

### 3.4 无隐藏载体回归断言

隐形文字功能已于 2026-12 下线（DECISIONS.md D11），且 STANDARDS 安全红线禁止重新引入。对应测试只锁「不存在」这一属性：HTML 无 style 同时含 color: 与 font-size: 的隐藏 div；PDF 文本层无 < 2pt 的极小字号 span。不锁任何措辞。

### 3.5 运行方式

```bash
# 容器内
.venv-container/bin/python -m pytest -q
```

提交前必须全绿。新增功能附带测试时，在交付说明中写明每个用例拦住什么 bug。

## 4. AI 生成测试的质检清单

本项目测试由 agent 生成或辅助生成是常态，测试不只是回归网，更是 agent 的迭代目标。提交前逐条自查：

- **弱断言**：断言「元素存在/页面加载」而非业务结果。对策：断言测**结果**不测**过程**——「删除后表里无此行」，而非「输出了删除提示」。
- **执行顺序依赖**：测试 B 假设测试 A 建了数据，单独跑就挂。对策：见 §3.3。
- **风格漂移**：生成的测试不遵守项目惯例。对策：生成 prompt 里放 3-5 个既有测试作样例，让风格从样例学，不从泛泛的「最佳实践」猜。
- **重复与幻觉**：相近功能的用例重叠膨胀；或测了需求里不存在的功能。对策：提交前查重；每个用例对照需求验收，答不出「拦住什么 bug」的删。
- **橡皮图章**：agent 遇到红灯时改测试迎合实现。对策：测试先行时先确认失败、再冻结测试写实现；实现与测试冲突时，人判断哪边错了。

## 5. 参考来源

- vLLM Contributing: docs.vllm.ai/en/latest/contributing/（测试充足性要求、禁止低价值 PR、AI 辅助代码全责政策）
- To What Extent Does Agent-generated Code Require Maintenance? — arXiv:2605.06464（AI 生成代码与测试的长期维护成本实证）
- Anthropic: Best practices for agentic coding（agentic TDD：先红、冻结测试、独立验证过拟合）
- AGENTS.md 惯例：给 agent 的规则文件要短、只收录重复踩过的坑——原则文件自身亦应如此
