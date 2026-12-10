"""Tests for main() CLI 参数分派。

统一手法：monkeypatch sys.argv + 把执行函数替换为哨兵，绝不起真 server /
真 TUI / 真写 PDF；SystemExit 用 pytest.raises 捕获退出码。
"""

import socket
import sys

import pytest

import main


def _set_argv(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["main.py", *argv])


@pytest.fixture(autouse=True)
def _no_real_db(monkeypatch):
    """main() 启动时会自动 init_schema()（旧库自动迁移）；本模块全部哨兵化，
    绝不触碰真实 cv_data/resume.db。"""
    monkeypatch.setattr(main, "init_schema", lambda: None)


class _FakeTuiWebServer:
    """textual_serve Server 哨兵：记录构造参数，serve() 空转。"""

    instances = []

    def __init__(self, command, host, port):
        self.command = command
        self.host = host
        self.port = port
        _FakeTuiWebServer.instances.append(self)

    def serve(self):
        pass


class TestInitDbDispatch:
    def test_init_db_refuses_non_empty_without_force(self, monkeypatch):
        """表非空且未加 --force：insert_sample_data 抛 RuntimeError → 退出码 1。"""
        monkeypatch.setattr("os.makedirs", lambda *a, **k: None)
        monkeypatch.setattr(main, "init_schema", lambda: None)

        def _refuse(force=False):
            raise RuntimeError("表 contact 已有数据")

        monkeypatch.setattr(main, "insert_sample_data", _refuse)
        _set_argv(monkeypatch, "--init-db")

        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1

    @pytest.mark.parametrize("extra_args,expected_force", [([], False), (["--force"], True)])
    def test_init_db_success_returns_normally(self, monkeypatch, extra_args, expected_force):
        """成功路径：正常返回（不 SystemExit），且 force 标志正确透传。"""
        calls = []
        monkeypatch.setattr("os.makedirs", lambda *a, **k: None)
        monkeypatch.setattr(main, "init_schema", lambda: None)
        monkeypatch.setattr(main, "insert_sample_data", lambda force=False: calls.append(force))
        _set_argv(monkeypatch, "--init-db", *extra_args)

        main.main()
        assert calls == [expected_force]

    def test_main_runs_init_schema_before_dispatch(self, monkeypatch):
        """自动迁移契约：任何命令分派前都先跑 init_schema（旧库启动即升级）。"""
        calls = []
        monkeypatch.setattr(main, "init_schema", lambda: calls.append(1))
        monkeypatch.setattr(main, "run_viewer", lambda **kw: None)
        _set_argv(monkeypatch, "--web")

        main.main()
        assert calls == [1]


class TestDualWebDispatch:
    """--web --edit 双开：编辑器后台线程 + 查看器主线程，两端口同时起效。"""

    def test_web_and_edit_starts_both(self, monkeypatch):
        """拦住：双开时只起其一（elif 互斥回退）或端口拿错。"""
        import threading
        editor_started = threading.Event()
        calls = []
        monkeypatch.setattr(
            main, "run_editor",
            lambda **kw: (calls.append(("editor", kw)), editor_started.set()),
        )
        monkeypatch.setattr(main, "run_viewer", lambda **kw: calls.append(("viewer", kw)))
        _set_argv(monkeypatch, "--web", "--edit")

        main.main()
        assert editor_started.wait(2), "编辑器线程未启动"
        assert ("viewer", {"host": "127.0.0.1", "port": 8080}) in calls
        assert ("editor", {"host": "127.0.0.1", "port": 5000}) in calls

    def test_web_and_edit_rejects_port(self, monkeypatch, capsys):
        """双开时 --port 有歧义 → exit 1，且两个 server 都未启动。"""
        calls = []
        monkeypatch.setattr(main, "run_editor", lambda **kw: calls.append(kw))
        monkeypatch.setattr(main, "run_viewer", lambda **kw: calls.append(kw))
        _set_argv(monkeypatch, "--web", "--edit", "--port", "9000")

        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
        assert "歧义" in capsys.readouterr().out
        assert calls == []


class TestPortDispatch:
    @pytest.mark.parametrize(
        "flag,target,default_port",
        [("--edit", "run_editor", 5000), ("--web", "run_viewer", 8080)],
    )
    def test_web_port_default_and_override(self, monkeypatch, flag, target, default_port):
        """--edit 默认 5000、--web 默认 8080；显式 --port 覆盖默认值。"""
        calls = []
        monkeypatch.setattr(main, target, lambda **kw: calls.append(kw))

        _set_argv(monkeypatch, flag)
        main.main()
        assert calls[-1]["port"] == default_port

        _set_argv(monkeypatch, flag, "--port", "3000")
        main.main()
        assert calls[-1]["port"] == 3000

    @pytest.mark.parametrize("extra_args,expected_port", [([], 8080), (["--port", "3000"], 3000)])
    def test_tui_web_port_default_and_override(self, monkeypatch, extra_args, expected_port):
        """--tui-web 默认 8080；显式 --port 覆盖默认值。"""
        _FakeTuiWebServer.instances = []
        monkeypatch.setattr("textual_serve.server.Server", _FakeTuiWebServer)
        _set_argv(monkeypatch, "--tui-web", *extra_args)

        main.main()
        assert _FakeTuiWebServer.instances[0].port == expected_port


class TestPdfDispatch:
    def test_pdf_full_detail_passed_through(self, monkeypatch):
        """--pdf out.pdf --full-detail：export_pdf 以 (path, full_detail=True) 被调用。"""
        calls = []
        monkeypatch.setattr(
            main, "export_pdf",
            lambda path, full_detail=False, variant_id=None: calls.append((path, full_detail)),
        )
        _set_argv(monkeypatch, "--pdf", "out.pdf", "--full-detail")

        main.main()
        assert calls == [("out.pdf", True)]

    def test_pdf_empty_path_exits_without_falling_into_tui(self, monkeypatch):
        """E3 回归：--pdf "" → 退出码 1，且绝不静默落入 TUI。"""
        tui_calls = []

        class _FakeApp:
            def run(self):
                tui_calls.append(1)

        monkeypatch.setattr(main, "CVApp", _FakeApp)
        _set_argv(monkeypatch, "--pdf", "")

        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
        assert tui_calls == []


class TestVariantCLI:
    """variant 子命令：全部为服务层薄壳，哨兵断言参数透传与输出契约。"""

    def test_bare_variant_prints_agent_quickstart(self, monkeypatch, capsys):
        """裸 variant（无子命令）：打印 agent 快速上手（完整闭环 + 手册路径）并 exit 1。

        拦住：无上下文的新 agent 会话面对 argparse 一句 usage 不知如何下手。
        """
        _set_argv(monkeypatch, "variant")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "variant create" in out and "variant apply" in out  # 完整闭环
        assert "origin_row_id" in out  # changes.json schema 骨架
        assert "docs/variant-workflow.md" in out  # 单一出处指针

    def test_variant_help_shows_quickstart(self, monkeypatch, capsys):
        """variant --help 的 epilog 同样带快速上手。"""
        _set_argv(monkeypatch, "variant", "--help")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 0
        assert "docs/variant-workflow.md" in capsys.readouterr().out

    def test_create_reads_jd_and_prints_guidance(self, monkeypatch, tmp_path, capsys):
        """create：jd 文件内容透传服务层；输出含两份必读文档路径 + schema 骨架 + apply 模板。

        拦住：跨会话 agent 拿不到操作手册（输出是唯一入口）。
        """
        jd = tmp_path / "jd.txt"
        jd.write_text("JD 原文内容", encoding="utf-8")
        calls = []
        monkeypatch.setattr(
            main.variants_service, "create_variant",
            lambda name, company=None, role=None, jd_text=None, note=None:
                calls.append({"name": name, "company": company, "role": role,
                              "jd_text": jd_text, "note": note}) or 7,
        )
        _set_argv(monkeypatch, "variant", "create", "--name", "acme-be",
                  "--company", "Acme", "--role", "后端", "--jd-file", str(jd))
        main.main()

        assert calls == [{"name": "acme-be", "company": "Acme", "role": "后端",
                          "jd_text": "JD 原文内容", "note": None}]
        out = capsys.readouterr().out
        assert "docs/ai-screening-guide.md" in out
        assert "docs/variant-workflow.md" in out
        assert "origin_row_id" in out  # schema 骨架
        assert "variant show acme-be" in out
        assert "variant apply acme-be changes.json" in out

    def test_create_unreadable_jd_file_exits(self, monkeypatch):
        _set_argv(monkeypatch, "variant", "create", "--name", "x",
                  "--jd-file", "/nonexistent/jd.txt")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1

    def test_show_prints_origin_ids_and_content(self, monkeypatch, capsys):
        """show：agent 写 changes.json 的行寻址来源，必须打出 origin_row_id 与字段值。"""
        monkeypatch.setattr(main.variants_service, "get_variant",
                            lambda ref: {"id": 3, "name": "x"})
        monkeypatch.setattr(
            main.variants_service, "get_variant_rows",
            lambda vid: {"experience": [{"variant_row_id": 9, "origin_row_id": 5,
                                         "period": "p", "company": "c",
                                         "summary": "s", "detail_markdown": "d"}]},
        )
        _set_argv(monkeypatch, "variant", "show", "x")
        main.main()
        out = capsys.readouterr().out
        assert "origin_row_id=5" in out
        assert "summary: s" in out

    def test_apply_passes_changes_and_prints_keyword_check(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setattr(main.variants_service, "get_variant",
                            lambda ref: {"id": 3, "name": "x"})
        received = []

        def _fake_apply(vid, changes):
            received.append((vid, changes))
            return {"applied": [{"table": "experience", "origin_row_id": 5,
                                 "field": "summary", "reason": "对齐 JD"}],
                    "keyword_check": [{"keyword": "K8s", "found": False}]}

        monkeypatch.setattr(main.variants_service, "apply_changes", _fake_apply)
        changes_file = tmp_path / "changes.json"
        changes_file.write_text('{"updates": [], "keywords": ["K8s"]}', encoding="utf-8")
        _set_argv(monkeypatch, "variant", "apply", "x", str(changes_file))
        main.main()

        assert received == [(3, {"updates": [], "keywords": ["K8s"]})]
        out = capsys.readouterr().out
        assert "experience" in out and "❌" in out

    @pytest.mark.parametrize("content", [None, "{not json"])
    def test_apply_bad_changes_file_exits(self, monkeypatch, tmp_path, content):
        """changes.json 不存在或非法 JSON → exit 1（不进入服务层）。"""
        monkeypatch.setattr(main.variants_service, "get_variant",
                            lambda ref: {"id": 3, "name": "x"})
        path = tmp_path / "changes.json"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        _set_argv(monkeypatch, "variant", "apply", "x", str(path))
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1

    def test_list_prints_variants(self, monkeypatch, capsys):
        monkeypatch.setattr(
            main.variants_service, "list_variants",
            lambda: [{"name": "acme-be", "company": "Acme", "role": None,
                      "change_count": 2, "created_at": "2026-12-09"}],
        )
        _set_argv(monkeypatch, "variant", "list")
        main.main()
        out = capsys.readouterr().out
        assert "acme-be" in out and "2" in out

    def test_delete_unknown_variant_exits(self, monkeypatch):
        def _raise(ref):
            raise ValueError(f"变体不存在: {ref}")

        monkeypatch.setattr(main.variants_service, "get_variant", _raise)
        _set_argv(monkeypatch, "variant", "delete", "ghost")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1


class TestPdfVariantDispatch:
    def test_pdf_with_variant_passes_variant_id(self, monkeypatch):
        monkeypatch.setattr(main.variants_service, "get_variant",
                            lambda ref: {"id": 5, "name": "acme"})
        calls = []
        monkeypatch.setattr(
            main, "export_pdf",
            lambda path, full_detail=False, variant_id=None:
                calls.append((path, full_detail, variant_id)),
        )
        _set_argv(monkeypatch, "--pdf", "out.pdf", "--variant", "acme")
        main.main()
        assert calls == [("out.pdf", False, 5)]

    def test_pdf_unknown_variant_exits_without_export(self, monkeypatch):
        def _raise(ref):
            raise ValueError(f"变体不存在: {ref}")

        monkeypatch.setattr(main.variants_service, "get_variant", _raise)
        export_calls = []
        monkeypatch.setattr(main, "export_pdf", lambda *a, **k: export_calls.append(1))
        _set_argv(monkeypatch, "--pdf", "out.pdf", "--variant", "ghost")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
        assert export_calls == []

    def test_variant_without_pdf_exits(self, monkeypatch):
        """--variant 单独使用（不带 --pdf）无意义 → exit 1。"""
        _set_argv(monkeypatch, "--variant", "acme")
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1


class TestTuiWebErrors:
    def test_non_addrinuse_oserror_does_not_report_port_occupied(self, monkeypatch, capsys):
        """E1 回归：serve() 抛非 EADDRINUSE 的 OSError（如 DNS 解析失败）→
        退出码 1，且输出不误报「端口被占用」。"""
        class _BoomServer:
            def __init__(self, **kw):
                pass

            def serve(self):
                raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

        monkeypatch.setattr("textual_serve.server.Server", _BoomServer)
        _set_argv(monkeypatch, "--tui-web")

        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "already in use" not in out
        assert "--port" not in out
