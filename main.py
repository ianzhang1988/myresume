#!/usr/bin/env python3
"""CLI entry point for CV TUI, PDF export, Web viewer/editor, and DB init."""

import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.app import CVApp
from cv_app.database import init_schema, get_db
from cv_app.pdf_exporter import export_pdf
from cv_app.web_editor import run_editor
from cv_app.web_viewer import run_viewer


SAMPLE_DATA = {
    "contact": [
        ("Name", "张三", 1, "main"),
        ("Email", "example@email.com", 2, "main"),
        ("Phone", "+86 138-0000-0000", 3, "main"),
        ("GitHub", "github.com/example", 4, "main"),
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
            "**高级后端工程师**，负责核心交易系统的架构设计与性能优化。主导微服务化改造，P99 延迟降低 **40%**\n\n- 设计高并发交易核心系统\n- 推动服务网格化改造",
            "# 高级后端工程师\n\n## 主要职责\n- 设计并落地高并发交易核心系统，日均处理订单量超千万\n- 推动服务网格化改造，将核心接口 P99 延迟降低 40%\n- 建立完善的可观测体系，包括链路追踪、指标监控与告警\n\n## 技术亮点\n- 基于 **Event Sourcing** 重构订单状态机，解决数据一致性问题\n- 自研分布式限流组件，支撑大促期间流量洪峰\n",
            1,
        ),
        (
            "2019.07 - 2022.02",
            "某创新科技企业",
            "**后端工程师**，参与 SaaS 平台从 0 到 1 的建设。负责用户中心、权限管理与计费系统",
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
                    "INSERT INTO experience (period, company, summary, detail_markdown, sort_order) VALUES (?, ?, ?, ?, ?)",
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
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Web server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Web server port (viewer/tui-web default: 8080, editor default: 5000)")
    args = parser.parse_args()

    if args.init_db:
        os.makedirs(os.path.join(os.path.dirname(__file__), "cv_data"), exist_ok=True)
        init_schema()
        try:
            insert_sample_data(force=args.force)
        except RuntimeError as e:
            print(f"Error: {e}")
            sys.exit(1)
        print("Database initialized with sample data.")
        return

    if args.pdf:
        export_pdf(args.pdf, full_detail=args.full_detail)
        print(f"PDF exported successfully to: {args.pdf}")
    elif args.edit:
        port = args.port if args.port is not None else 5000
        print(f"Starting web editor at http://{args.host}:{port}")
        try:
            run_editor(host=args.host, port=port)
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
    elif args.web:
        port = args.port if args.port is not None else 8080
        print(f"Starting web viewer at http://{args.host}:{port}")
        try:
            run_viewer(host=args.host, port=port)
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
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
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
        except KeyboardInterrupt:
            pass
    else:
        app = CVApp()
        app.run()


if __name__ == "__main__":
    main()
