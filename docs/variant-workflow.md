# 变体工作流手册（agent 操作指南）

> 读者：为某个 JD 制作简历变体的 agent（可能是没有历史对话上下文的新会话）。
> 本手册是 changes.json 格式与工作流的**单一出处**；写作纪律（断言式写法、
> JD 三步对齐法、真实性红线）见 [ai-screening-guide.md](ai-screening-guide.md)，
> 生成 changes.json 前两者都必读。

## 工作流五步

```bash
# 1. 建变体（master 纯快照，零修改）
python main.py variant create --name <公司-岗位> --company <公司> --role <岗位> --jd-file jd.txt

# 2. 查看变体行（拿到 origin_row_id 与当前内容——写 changes.json 的事实依据）
python main.py variant show <公司-岗位>

# 3. 生成 changes.json（格式见下）→ 给用户审批

# 4. 应用已批准的改动（单事务，任一不合法整体回滚；幂等，可重复 apply）
python main.py variant apply <公司-岗位> changes.json

# 5. 导出 / 预览
python main.py --pdf 简历-<公司>-<岗位>.pdf --variant <公司-岗位>
# 或 Web 查看器直达端点: http://127.0.0.1:8080/variant/<id>
```

终审与精修由用户在编辑器 diff 页完成（不在本手册范围）；master 永远不动。

## changes.json 格式（v1 仅支持 updates）

```json
{
  "updates": [
    {
      "table": "experience",
      "origin_row_id": 5,
      "field": "summary",
      "value": "用 Go 重构订单核心链路，QPS 提升 3 倍，P99 延迟降低 40%",
      "reason": "JD 强调高并发与 Go；detail 有实绩但 summary 漏词"
    }
  ],
  "keywords": ["Kubernetes", "微服务"]
}
```

字段规则：

| 字段 | 规则 |
|---|---|
| `table` | 仅允许 `intro` / `experience` / `other_info`（contact 不做变体） |
| `origin_row_id` | master 源行 id，用 `variant show <name>` 查得；只能引用本变体快照里存在的行 |
| `field` | 该表业务列之一（`intro`: content/section_type/sort_order；`experience`: period/company/position/summary/detail_markdown/sort_order；`other_info`: title/summary/detail_markdown/sort_order）；id/variant_id/origin_row_id 不可改 |
| `value` | 字符串，完整替换该字段（不是 diff 补丁） |
| `reason` | 可选，改动理由；会打印在 apply 输出里供用户审批追溯 |
| `keywords` | 可选，顶层数组；apply 后在变体全文中大小写不敏感复验每个词并打印 ✅/❌ |

纪律：

- 写 updates 前先 `variant show` 拿到现状——value 是**整段替换**，必须在原文基础上改写，不能凭空写
- 每条 update 都写 `reason`：changes.json 同时是审批物、应用输入、存档记录，三者同源
- apply 是幂等的：用户不满意就改 changes.json 重新 apply，不用重建变体
- v1 不支持新增/删除行（inserts/deletes 留待 v2）；需要时告知用户手工处理
