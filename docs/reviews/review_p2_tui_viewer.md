## TUI 查看器审查

### 亮点

- **D03 布局比例严格实现**：`app.py` 中三栏 `#section1`、`#section2`、`#section3` 高度分别为 `2fr`、`2fr`、`1fr`，与 DECISIONS.md D03 完全一致。`ContactPanel` 采用 `height: auto; max-height: 7;` 与 `IntroPanel` 的 `height: 1fr` 在 Section1 内部分配合理，视觉平衡度符合设计意图。
- **ContentSwitcher 就地切换体验流畅**：`ExperiencePanel` 与 `OtherPanel` 均使用 `ContentSwitcher` 在同一容器内切换列表与详情视图，避免了页面层级跳转，交互路径短且直观。
- **Textual 消息冒泡机制运用得当**：`DetailView.BackPressed` 与 `DataTable.RowSelected` 均通过 Textual 命名约定处理器（`on_detail_view_back_pressed`、`on_data_table_row_selected`）自动接收，父子组件间无需直接引用，耦合度低。
- **ClickableDataTable 空区域过滤完善**：`_on_click` 中通过 `event.style.meta` 检查 `out_of_bounds` 与有效行范围，避免了点击表头、分隔线或空白区域时误触发详情跳转。
- **DetailView 内容更新细节处理到位**：`update_content()` 根据 `summary` 和 `title` 是否为空来动态设置对应 widget 的 `display` 属性，防止空 Markdown 块产生无意义的垂直占位。

### 问题

| 严重度 | 位置 | 描述 | 建议 |
|---|---|---|---|
| 🔴 高 | `detail_view.py` 第1、50行 | **D08 决策与实现不一致**：DECISIONS.md D08 明确要求 Back 按钮使用 `Static("←")` + CSS hover，且状态标记为“已实施”。但代码实际使用了 `Button("←", variant="primary")`，Button 默认带边框和最小高度，与 D08 追求的“轻量、仅占1行”目标相悖。 | 将 `Button` 替换为 `Static("←")`，并移除 Button 相关 CSS；按 D08 描述添加 hover 样式与点击事件处理，保持 `escape` 键盘支持。 |
| 🟡 中 | `contact_panel.py` 第39行<br>`intro_panel.py` 第32行<br>`experience_panel.py` 第41行<br>`other_panel.py` 第34行 | **数据库查询在 `compose()` 中同步执行**：四个 Panel 均在 `compose()` 中同步调用数据库查询函数。Textual 的 `compose()` 为同步方法，若查询耗时（如未来数据库改为远程、数据量增大）将直接阻塞应用启动，用户会感知到启动卡顿或无响应。 | 将数据加载移至 `on_mount()` 中的异步 Worker（`self.run_worker`）执行，查询完成后通过 `self.call_from_thread` 或 ` Reactive ` / `watch` 更新 UI；若保持简单，至少使用 `self.call_after_refresh(self.load_data)` 避免阻塞初始渲染。 |
| 🟡 中 | `clickable_table.py` 第10行 | **依赖 Textual 内部私有 API**：代码访问了 `self._data`，这是 `DataTable` 的私有属性（以下划线 `_` 开头），不属于 Textual 公共 API 保证范围。Textual 版本升级时该属性可能更名或移除，将导致运行时 `AttributeError`。 | 统一使用公共 API `len(self.rows)` 替代 `len(self._data)`，消除版本升级风险。 |
| 🟢 低 | `contact_panel.py` 第49行 | **Phone 类型跳过的意图不明**：`if c.type == "Phone": continue` 未附加任何注释，维护者无法判断这是业务需求（如 Phone 在其他位置展示）还是历史遗留的调试代码。 | 添加注释说明跳过 Phone 的原因，例如 `# Phone displayed separately in footer / omitted by design`。 |
| 🟢 低 | `detail_view.py` 第79行 | **`on_key` 事件处理器类型注解缺失**：`def on_key(self, event)` 缺少 `events.Key` 类型注解，与项目中其他事件处理器（如 `on_button_pressed`、`on_data_table_row_selected`）风格不一致，影响静态类型检查和 IDE 自动补全。 | 将签名改为 `def on_key(self, event: events.Key) -> None:`，并补全 `events` 的导入。 |

### 建议

- **数据加载模式优化**：即使当前使用本地 SQLite 查询速度极快，也建议在 `ExperiencePanel` 和 `OtherPanel` 中采用惰性加载或缓存策略。例如，在 `__init__` 中仅初始化空数据结构，在 `on_mount` 中填充，这样 `compose()` 保持轻量，也便于后续接入异步数据源。
- **ClickableDataTable 健壮性增强**：除 `_data` 外，`_on_click` 中使用的 `event.style.meta` 是 Textual 渲染元数据的标准用法，属于稳定机制，无需修改。但建议为 `ClickableDataTable` 添加单元测试，覆盖“点击有效行”、“点击表头”、“点击空区域”三种场景，防止 Textual 升级后行为变化。
- **Back 按钮统一封装**：若未来在更多 Panel 中引入详情视图，建议将 D08 风格的 Back 按钮（`Static("←")` + CSS + 点击/键盘事件）封装为独立的小型 widget（如 `BackButton`），避免在多个面板中重复实现样式和交互逻辑。
- **全局导航快捷键**：`DetailView` 已支持 `escape` 返回，体验良好。可考虑在 `ExperiencePanel` 和 `OtherPanel` 中支持 `j/k` 或 `↑/↓` 快速浏览表格行，进一步提升键盘操作效率。
