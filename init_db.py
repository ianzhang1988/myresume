#!/usr/bin/env python3
"""Initialize the resume database with sample data."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.database import init_schema, get_connection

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


def insert_sample_data():
    conn = get_connection()
    cur = conn.cursor()

    # Clear existing data
    for table in ["contact", "intro", "experience", "other_info"]:
        cur.execute(f"DELETE FROM {table}")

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
    conn.close()


if __name__ == "__main__":
    os.makedirs(os.path.join(os.path.dirname(__file__), "cv_data"), exist_ok=True)
    init_schema()
    insert_sample_data()
    print("Database initialized with sample data.")
