#!/usr/bin/env python3
"""CLI entry point for CV TUI, PDF export, Web viewer/editor, and DB init."""

import argparse
import errno
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.app import CVApp
from cv_app.database import init_schema, get_db
from cv_app.pdf_exporter import export_pdf
from cv_app.web_editor import run_editor
from cv_app.web_viewer import run_viewer
from cv_app import variants as variants_service


SAMPLE_DATA = {
    "contact": [
        ("Name", "张三", 1, "main"),
        ("Email", "example@email.com", 2, "main"),
        ("Phone", "+86 138-0000-0000", 3, "main"),
        ("GitHub", "https://github.com/example", 4, "link"),
        ("访问简历查看详情", "http://localhost:8080/resume", 5, "link"),
    ],
    "intro": [
        ("basic", "# 自我介绍\n\n热爱技术的全栈工程师，拥有 5 年以上互联网产品开发经验。擅长系统架构设计、性能优化以及团队协作。持续关注云原生、AI 应用等前沿领域。", 1),
        ("skills", "# 技能栈\n\n- **语言**: Python, Go, TypeScript, SQL\n- **后端**: Django, FastAPI, Gin\n- **前端**: React, Vue, Textual\n- **基础设施**: Docker, Kubernetes, AWS\n- **数据**: PostgreSQL, Redis, ClickHouse", 2),
    ],
    "experience": [
        (
            "2022.03 - 至今",
            "某知名互联网公司",
            "高级后端工程师",
            "负责核心交易系统的架构设计与性能优化。主导微服务化改造，P99 延迟降低 **40%**\n\n- 设计高并发交易核心系统\n- 推动服务网格化改造",
            "# 高级后端工程师\n\n## 主要职责\n- 设计并落地高并发交易核心系统，日均处理订单量超千万\n- 推动服务网格化改造，将核心接口 P99 延迟降低 40%\n- 建立完善的可观测体系，包括链路追踪、指标监控与告警\n\n## 技术亮点\n- 基于 **Event Sourcing** 重构订单状态机，解决数据一致性问题\n- 自研分布式限流组件，支撑大促期间流量洪峰\n",
            1,
        ),
        (
            "2019.07 - 2022.02",
            "某创新科技企业",
            "后端工程师",
            "参与 SaaS 平台从 0 到 1 的建设。负责用户中心、权限管理与计费系统",
            "# 后端工程师\n\n## 主要职责\n- 负责用户中心、权限管理、计费系统等中台模块开发\n- 设计多租户数据隔离方案，支持数千家企业客户\n\n## 技术亮点\n- 引入 GraphQL 统一 BFF 层，减少前端对接成本 30%\n- 搭建基于 GitLab CI + ArgoCD 的 DevOps 流水线\n",
            2,
        ),
    ],
    "other_info": [
        (
            "开源贡献",
            "活跃的开源社区贡献者，维护多个 **Python** 工具库。累计 Star **2k+**",
            "# 开源贡献\n\n- [textual-cv](https://github.com/example/textual-cv): 基于 Textual 的简历展示工具\n- [fastapi-cache](https://github.com/example/fastapi-cache): 高性能缓存中间件\n\n累计获得 Star 2k+，Issue 响应时间 < 24h。",
            1,
        ),
        (
            "技术博客",
            "持续在个人博客输出技术文章，累计阅读量超 **50 万**",
            "# 技术博客\n\n代表作：\n- 《高并发系统设计的十个关键点》\n- 《从 0 搭建 Kubernetes 集群》\n- 《Python 异步编程最佳实践》\n",
            2,
        ),
    ],
}


TABLES = ["contact", "intro", "experience", "other_info"]

GUIDE_PATH = "docs/ai-screening-guide.md"
WORKFLOW_PATH = "docs/variant-workflow.md"

_CHANGES_SCHEMA_HINT = """changes.json 格式（v1 仅 updates）:
  {"updates": [{"table": "experience", "origin_row_id": <show 查得>,
                "field": "summary", "value": "整段替换的新文本", "reason": "对齐理由"}],
   "keywords": ["可选，apply 后复验"]}"""

# variant 无子命令时打印（也是 variant --help 的 epilog）：
# 读者常是无上下文的新 agent 会话，给出完整闭环而不只是参数列表
_VARIANT_QUICKSTART = f"""变体（per-JD 定制快照）agent 快速上手:
  1. python main.py variant create --name <公司-岗位> --company <公司> --role <岗位> --jd-file jd.txt
  2. python main.py variant show <name>            # 拿 origin_row_id 与当前内容（写 changes.json 的事实依据）
  3. 生成 changes.json → 给用户审批（写作纪律必读 {GUIDE_PATH}）
  4. python main.py variant apply <name> changes.json   # 单事务、幂等，不满意改后重新 apply
  5. python main.py --pdf 简历.pdf --variant <name>     # 或 Web 查看器 /variant/<id>

{_CHANGES_SCHEMA_HINT}

纪律: master 永远不动；每条 update 写 reason；终审/精修由用户在编辑器 diff 页完成。
完整手册（单一出处）: {WORKFLOW_PATH}"""


def _handle_variant(args) -> None:
    """variant 子命令分派：全部为 cv_app.variants 服务层的薄壳。"""
    if args.variant_action is None:
        print(_VARIANT_QUICKSTART)
        sys.exit(1)
    try:
        if args.variant_action == "create":
            jd_text = None
            if args.jd_file:
                with open(args.jd_file, encoding="utf-8") as f:
                    jd_text = f.read()
            variant_id = variants_service.create_variant(
                args.name, company=args.company, role=args.role,
                jd_text=jd_text, note=args.note,
            )
            print(f"变体已创建: id={variant_id} name={args.name}")
            print("下一步：")
            print(f"  1. 查看变体行（获取 origin_row_id 与当前内容）: python main.py variant show {args.name}")
            print(f"  2. 生成 changes.json 前必读 {GUIDE_PATH}（写作纪律）与 {WORKFLOW_PATH}（格式手册）")
            print(_CHANGES_SCHEMA_HINT)
            print(f"  3. 应用已批准改动: python main.py variant apply {args.name} changes.json")
        elif args.variant_action == "show":
            variant = variants_service.get_variant(args.name)
            print(f"变体: {variant['name']} (id={variant['id']})")
            rows_by_table = variants_service.get_variant_rows(variant["id"])
            for table, rows in rows_by_table.items():
                print(f"== {table} ==")
                for r in rows:
                    print(f"--- origin_row_id={r['origin_row_id']} (variant_row_id={r['variant_row_id']})")
                    for k, v in r.items():
                        if k in ("variant_row_id", "origin_row_id"):
                            continue
                        print(f"{k}: {v}")
        elif args.variant_action == "apply":
            variant = variants_service.get_variant(args.name)
            with open(args.changes_file, encoding="utf-8") as f:
                changes = json.load(f)
            result = variants_service.apply_changes(variant["id"], changes)
            print(f"已应用 {len(result['applied'])} 条改动:")
            for a in result["applied"]:
                reason = f"  # {a['reason']}" if a.get("reason") else ""
                print(f"  {a['table']}[origin={a['origin_row_id']}].{a['field']}{reason}")
            if result["keyword_check"]:
                print("关键词复验:")
                for k in result["keyword_check"]:
                    mark = "✅" if k["found"] else "❌"
                    print(f"  {mark} {k['keyword']}")
        elif args.variant_action == "list":
            variants = variants_service.list_variants()
            if not variants:
                print("（无变体）")
                return
            for v in variants:
                meta = " / ".join(p for p in (v["company"], v["role"]) if p)
                print(f"{v['name']}\t{meta}\t改动 {v['change_count']} 条\t{v['created_at']}")
        elif args.variant_action == "delete":
            variant = variants_service.get_variant(args.name)
            variants_service.delete_variant(variant["id"])
            print(f"变体已删除: {args.name}")
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"Error: {e}")
        sys.exit(1)


def insert_sample_data(force: bool = False):
    with get_db() as conn:
        cur = conn.cursor()

        if not force:
            for table in TABLES:
                count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if count > 0:
                    raise RuntimeError(
                        f"表 {table} 已有 {count} 条数据。为避免误删，请使用 --force 确认覆盖。"
                    )

        for table in TABLES:
            cur.execute(f"DELETE FROM {table}")

        # 重置自增计数器（sqlite_sequence 仅在 AUTOINCREMENT 表插入过数据后才存在）
        seq_exists = cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if seq_exists:
            placeholders = ", ".join("?" for _ in TABLES)
            cur.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})", TABLES)

        for table, rows in SAMPLE_DATA.items():
            if table == "contact":
                cur.executemany(
                    "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
                    rows,
                )
            elif table == "intro":
                cur.executemany(
                    "INSERT INTO intro (section_type, content, sort_order) VALUES (?, ?, ?)",
                    rows,
                )
            elif table == "experience":
                cur.executemany(
                    "INSERT INTO experience (period, company, position, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                    rows,
                )
            elif table == "other_info":
                cur.executemany(
                    "INSERT INTO other_info (title, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?)",
                    rows,
                )

        conn.commit()


def main():
    parser = argparse.ArgumentParser(description="CV TUI viewer, PDF exporter, Web viewer and editor")
    parser.add_argument("--pdf", type=str, metavar="PATH", help="Export resume to PDF file")
    parser.add_argument("--full-detail", action="store_true", help="Include full detail content in PDF export")
    parser.add_argument("--web", action="store_true", help="Launch read-only web viewer")
    parser.add_argument("--edit", action="store_true", help="Launch web editor to edit resume data")
    parser.add_argument("--tui-web", action="store_true", help="Serve TUI app in browser via textual serve")
    parser.add_argument("--init-db", action="store_true", help="Initialize database with sample data")
    parser.add_argument("--force", action="store_true", help="With --init-db: overwrite existing data (required when tables are not empty)")
    parser.add_argument("--variant", type=str, metavar="NAME", help="With --pdf: export the named variant instead of master")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Web server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Web server port (viewer/tui-web default: 8080, editor default: 5000; 不可与 --web --edit 双开同用)")

    subparsers = parser.add_subparsers(dest="command")
    variant_parser = subparsers.add_parser(
        "variant", help="管理简历变体（per-JD 定制快照）",
        epilog=_VARIANT_QUICKSTART, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    variant_sub = variant_parser.add_subparsers(dest="variant_action")

    create_p = variant_sub.add_parser("create", help="从 master 创建纯快照变体")
    create_p.add_argument("--name", required=True, help="变体名（唯一，通常用 公司-岗位）")
    create_p.add_argument("--company", help="目标公司")
    create_p.add_argument("--role", help="目标岗位")
    create_p.add_argument("--jd-file", help="JD 原文文件路径（存入变体供追溯）")
    create_p.add_argument("--note", help="备注")

    apply_p = variant_sub.add_parser("apply", help="应用已批准的 changes.json（单事务）")
    apply_p.add_argument("name", help="变体名")
    apply_p.add_argument("changes_file", help="changes.json 文件路径")

    show_p = variant_sub.add_parser("show", help="查看变体全部行（origin_row_id + 当前内容）")
    show_p.add_argument("name", help="变体名")

    variant_sub.add_parser("list", help="列出全部变体及改动条数")

    delete_p = variant_sub.add_parser("delete", help="删除变体及其全部行")
    delete_p.add_argument("name", help="变体名")

    args = parser.parse_args()

    # 所有命令共享：启动即保证 schema 最新（幂等，旧库自动迁移）
    init_schema()

    if args.command == "variant":
        _handle_variant(args)
        return

    if args.init_db:
        try:
            insert_sample_data(force=args.force)
        except RuntimeError as e:
            print(f"Error: {e}")
            sys.exit(1)
        print("Database initialized with sample data.")
        return

    if args.variant and args.pdf is None:
        print("Error: --variant 只能与 --pdf 搭配使用。")
        sys.exit(1)

    if args.pdf is not None:
        if not args.pdf:
            print("Error: --pdf requires a non-empty output path.")
            sys.exit(1)
        variant_id = None
        if args.variant:
            try:
                variant_id = variants_service.get_variant(args.variant)["id"]
            except ValueError as e:
                print(f"Error: {e}")
                sys.exit(1)
        export_pdf(args.pdf, full_detail=args.full_detail, variant_id=variant_id)
        print(f"PDF exported successfully to: {args.pdf}")
    elif args.web and args.edit:
        # 双开：编辑器后台线程 + 查看器主线程（Ctrl+C 退出主线程，daemon 线程随之结束）。
        # --port 只有一个值无法同时指定两个端口，歧义直接拒绝。
        if args.port is not None:
            print("Error: --web --edit 双开时 --port 有歧义：查看器固定 8080、编辑器固定 5000，请去掉 --port。")
            sys.exit(1)
        import threading
        editor_thread = threading.Thread(
            target=run_editor, kwargs={"host": args.host, "port": 5000}, daemon=True,
        )
        editor_thread.start()
        print(f"Starting web editor at http://{args.host}:5000")
        print(f"Starting web viewer at http://{args.host}:8080")
        run_viewer(host=args.host, port=8080)
    elif args.edit:
        port = args.port if args.port is not None else 5000
        print(f"Starting web editor at http://{args.host}:{port}")
        run_editor(host=args.host, port=port)
    elif args.web:
        port = args.port if args.port is not None else 8080
        print(f"Starting web viewer at http://{args.host}:{port}")
        run_viewer(host=args.host, port=port)
    elif args.tui_web:
        port = args.port if args.port is not None else 8080
        script_path = os.path.abspath(__file__)
        from textual_serve.server import Server
        server = Server(
            command=f"{sys.executable} {script_path}",
            host=args.host,
            port=port,
        )
        print(f"Serving TUI on http://{args.host}:{port}")
        try:
            server.serve()
        except OSError as e:
            if e.errno == errno.EADDRINUSE:
                print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            else:
                print(f"Error: {e}")
            sys.exit(1)
        except KeyboardInterrupt:
            pass
    else:
        app = CVApp()
        app.run()


if __name__ == "__main__":
    main()
