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
            main, "export_pdf", lambda path, full_detail=False: calls.append((path, full_detail))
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
