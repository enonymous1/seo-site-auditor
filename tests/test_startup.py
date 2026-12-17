"""Easy local startup: start scripts and `serve --open`."""

from __future__ import annotations

import argparse
import socket
import stat
import sys
from pathlib import Path

import pytest

from seo_auditor import cli

ROOT = Path(__file__).resolve().parent.parent


def test_start_bat_is_ascii_crlf_and_complete():
    data = (ROOT / "start.bat").read_bytes()
    data.decode("ascii")  # pure ASCII, no BOM needed
    assert data.count(b"\n") == data.count(b"\r\n"), "start.bat must use CRLF throughout"
    text = data.decode("ascii")
    assert 'cd /d "%~dp0"' in text  # runs from the script folder, double-click safe
    assert "py -3 -m venv .venv" in text  # py launcher first
    assert "python -m venv .venv" in text  # python fallback
    assert "-m pip install -e ." in text  # first-run install
    assert "serve --open" in text
    assert "pause" in text  # window stays open on error / missing Python


def test_start_sh_is_ascii_and_complete():
    data = (ROOT / "start.sh").read_bytes()
    data.decode("ascii")
    assert b"\r" not in data, "start.sh must use LF throughout"
    text = data.decode("ascii")
    assert text.startswith("#!/usr/bin/env bash")
    assert "python3 -m venv .venv" in text
    assert "python -m venv .venv" in text  # python fallback
    assert "-m pip install -e ." in text
    assert "exec .venv/bin/seo-auditor serve --open" in text
    if sys.platform != "win32":  # NTFS checkouts do not carry the exec bit
        assert (ROOT / "start.sh").stat().st_mode & stat.S_IXUSR


def test_serve_open_flag_parses(capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["serve", "--help"])
    assert excinfo.value.code == 0
    assert "--open" in capsys.readouterr().out


class _FakeTimer:
    instances: list[_FakeTimer] = []

    def __init__(self, delay, function, args=()):
        self.delay = delay
        self.function = function
        self.args = args
        self.daemon = False
        _FakeTimer.instances.append(self)

    def start(self):
        pass


def test_serve_open_opens_actual_bound_url_after_probing(monkeypatch, tmp_path):
    opened: list[str] = []
    ran: dict = {}

    class FakeApp:
        def run(self, host, port):
            ran["host"] = host
            ran["port"] = port

    import seo_auditor.app as app_module

    monkeypatch.setattr(app_module, "create_app", lambda db_path: FakeApp())
    monkeypatch.setattr(cli.webbrowser, "open", lambda url: opened.append(url) or True)
    _FakeTimer.instances = []
    monkeypatch.setattr(cli.threading, "Timer", _FakeTimer)

    # Occupy the requested port so probing must move upward.
    with socket.socket() as blocker:
        blocker.bind(("127.0.0.1", 0))
        busy_port = blocker.getsockname()[1]
        args = argparse.Namespace(
            host="127.0.0.1",
            port=busy_port,
            db=str(tmp_path / "test.sqlite3"),
            open=True,
        )
        assert cli._serve(args) == 0

    assert ran["port"] != busy_port
    assert len(_FakeTimer.instances) == 1
    timer = _FakeTimer.instances[0]
    assert timer.daemon is True
    assert timer.delay > 0  # server gets a head start before the browser opens
    timer.function(*timer.args)
    assert opened == [f"http://127.0.0.1:{ran['port']}/"]


def test_serve_without_open_schedules_no_browser(monkeypatch, tmp_path):
    class FakeApp:
        def run(self, host, port):
            pass

    import seo_auditor.app as app_module

    monkeypatch.setattr(app_module, "create_app", lambda db_path: FakeApp())
    _FakeTimer.instances = []
    monkeypatch.setattr(cli.threading, "Timer", _FakeTimer)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    args = argparse.Namespace(
        host="127.0.0.1", port=free_port, db=str(tmp_path / "test.sqlite3"), open=False
    )
    assert cli._serve(args) == 0
    assert _FakeTimer.instances == []


def test_browser_open_failure_never_raises(monkeypatch, capsys):
    def boom(url):
        raise RuntimeError("no browser here")

    monkeypatch.setattr(cli.webbrowser, "open", boom)
    assert cli._open_browser("http://127.0.0.1:8765/") is False
    assert "open http://127.0.0.1:8765/ manually" in capsys.readouterr().out
