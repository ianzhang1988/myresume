## CLI 入口审查

**审查对象**: `/workspace/CV/main.py`  
**审查范围**: CLI 参数解析、模式分发、错误处理、导入设计  
**关联文件**: `cv_app/app.py`, `cv_app/pdf_exporter.py`, `cv_app/web_editor.py`, `cv_app/web_viewer.py`

---

### 亮点

- **延迟导入 `textual_serve`**：`--tui-web` 分支内才 `from textual_serve.server import Server`，避免将 `textual-serve` 变成全局硬依赖，降低非 web 用户的安装负担。
- **默认绑定本地地址**：`--host` 默认为 `127.0.0.1`，所有 web 相关模式（`--web`, `--edit`, `--tui-web`）均遵循此默认值，符合最小暴露面原则。
- **`if…elif…else` 分发链**：保证一次调用只会进入单一模式，避免多模式并发执行导致端口冲突或逻辑混乱。
- **TUI 降级兜底**：当用户不提供任何模式标志时，默认启动 `CVApp().run()`，行为直观且符合惯例。
- **KeyboardInterrupt 优雅退出**：`--tui-web` 模式下捕获 `KeyboardInterrupt` 并静默退出，避免打印冗长堆栈。

---

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 中 | `main.py:19-23` | 模式标志（`--pdf`, `--web`, `--edit`, `--tui-web`）并非真正互斥。用户同时传入 `--pdf out.pdf --web` 时，`--web` 被静默忽略，无警告或报错。 | 使用 `argparse.add_mutually_exclusive_group()` 强制互斥；或在解析后检测多标志并打印警告/报错。 |
| 中 | `main.py:20,28-30` | `--full-detail` 仅在 `--pdf` 模式下有意义，但 CLI 允许与其他模式混用且无提示。 | 在非 PDF 模式下传入 `--full-detail` 时打印警告，如：`Warning: --full-detail is ignored without --pdf`。 |
| 中 | `main.py:24-25,28-54` | `--host` 与 `--port` 在 `--pdf` 模式下完全无效，但 CLI 接受这些组合无提示。 | 增加参数校验：若 `--pdf` 与 `--host`/`--port` 同时出现，给予用户提示。 |
| 高 | `main.py:29` | `export_pdf()` 调用完全无 `try/except`。若路径不可写、磁盘满、模板渲染失败或 PyMuPDF (`fitz`) 异常，程序直接抛出未捕获异常并打印完整堆栈。 | 包裹 `try/except`，捕获 `fitz.FitzError`、`OSError`、`Exception` 等，输出友好的错误信息（如 `"PDF export failed: {e}"`）并设置非零退出码（`sys.exit(1)`）。 |
| 中 | `main.py:32-38` | `run_editor()` / `run_viewer()` 未处理端口占用（`OSError: [Errno 98] Address already in use`）。Flask 默认会抛异常并终止。 | 包裹 `try/except OSError`，提示用户端口已被占用，建议使用 `--port` 更换。 |
| 低 | `main.py:9` | `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` 在运行时修改 `sys.path`，副作用大，且可通过 `python -m cv_app.main` 或 `pip install -e .` 避免。 | 移除该行，改用包相对导入或要求以模块方式运行；若必须保留，添加注释说明原因。 |
| 低 | `main.py:6` | `subprocess` 被导入但整个文件中无任何引用，为无效导入。 | 删除 `import subprocess`。 |
| 低 | `main.py:41-44` | `--tui-web` 的 `Server(command=...)` 使用字符串拼接命令，若路径含空格可能导致解析错误。 | 优先使用列表传参（若 `textual_serve.Server` 支持）或对 `script_path` 加引号处理。 |
| 低 | `main.py:25,32-40` | 端口默认值逻辑（8080 / 5000）分散在三个 `elif` 分支中，维护成本略高。 | 提取常量 `DEFAULT_VIEWER_PORT = 8080`、`DEFAULT_EDITOR_PORT = 5000`，或封装 `resolve_port(mode, user_port)` 函数。 |
| 低 | `main.py:39-52` | `--tui-web` 仅捕获 `KeyboardInterrupt`，未捕获 `Server` 启动失败（如端口占用、依赖缺失、`textual_serve` 版本不兼容等）。 | 增加对 `Exception` 的捕获，提供可读错误信息。 |
| 低 | 测试覆盖 | `tests/` 目录下无任何针对 CLI 入口（`main.py`）的单元测试，无法自动化验证参数解析和模式分发。 | 新增 `tests/test_cli.py`，使用 `argparse` 或 `subprocess`/`pytest` 对各个分支进行覆盖。 |

---

### 建议

1. **引入互斥组或显式校验**  
   当前 `if…elif…` 的优先级隐含了 `--pdf > --edit > --web > --tui-web > TUI`，但用户无法从 `--help` 中得知这一优先级。建议在 `argparse` 中使用互斥组，或在 `main()` 开头显式检查互斥性：
   ```python
   modes = [args.pdf, args.edit, args.web, args.tui_web]
   if sum(bool(m) for m in modes) > 1:
       parser.error("Only one mode flag (--pdf, --edit, --web, --tui-web) can be used at a time.")
   ```

2. **统一端口默认值**  
   将端口默认值提升为模块级常量，避免魔法数字散落在分支中：
   ```python
   DEFAULT_VIEWER_PORT = 8080
   DEFAULT_EDITOR_PORT = 5000
   ```

3. **为 PDF 分支增加错误边界**  
   `export_pdf` 涉及文件 I/O、外部库（PyMuPDF）和模板渲染，是高风险操作。建议在 `main.py` 层增加保护：
   ```python
   try:
       export_pdf(args.pdf, full_detail=args.full_detail)
       print(f"PDF exported successfully to: {args.pdf}")
   except Exception as e:
       print(f"Error: Failed to export PDF: {e}", file=sys.stderr)
       sys.exit(1)
   ```

4. **清理未使用导入并优化 `sys.path`**  
   删除 `import subprocess`，并评估是否可以移除 `sys.path.insert`。若项目已通过 `pip install -e .` 或 `PYTHONPATH` 管理路径，则该语句多余；若必须保留，应补充注释说明其必要性。

5. **为 `textual_serve` 命令增加健壮性**  
   `f"{sys.executable} {script_path}"` 可改为 `shlex.join([sys.executable, script_path])`（Python 3.8+），以防止路径中包含空格或特殊字符时命令解析失败。

6. **补充 CLI 测试**  
   建议至少覆盖以下场景：
   - 无参数时启动 TUI（可 mock `CVApp.run`）
   - `--pdf` 分支参数解析及 `export_pdf` 调用
   - `--web` / `--edit` / `--tui-web` 端口解析逻辑
   - 多模式同时传入时的报错行为
   - `--help` 输出可用性

---

### 结论

`main.py` 的 CLI 设计整体清晰，参数命名直观，模式分发简单有效。主要风险集中在 **参数互斥性不足**、**PDF 分支无错误处理** 以及 **`sys.path` 副作用** 三个方面。建议优先修复互斥校验和 PDF 异常捕获，以提升 CLI 的健壮性和用户体验。
