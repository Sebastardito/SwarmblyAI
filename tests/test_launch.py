"""The launcher (launch.sh → installer/launch.py) and the installer's update mode."""
from __future__ import annotations

import http.server
import importlib.util
import json
import os
import subprocess
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "installer" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


launch = _load("launch")
install = _load("install")


class _Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = json.dumps({"status": "ok", "version": "0.9.0", "node_id": "abc123def456"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def fake_app():
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Health)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def _venv(root: Path) -> Path:
    venv = root / ".venv"
    entry = launch.app_entry(venv)
    entry.parent.mkdir(parents=True)
    entry.write_text("#!/bin/sh\n", encoding="utf-8")
    entry.chmod(0o755)
    return venv


def test_the_installation_is_found_from_install_json_or_venv(tmp_path):
    assert launch.find_venv(tmp_path) is None
    venv = _venv(tmp_path)
    assert launch.find_venv(tmp_path) == venv
    other = tmp_path / "elsewhere"
    launch.app_entry(other).parent.mkdir(parents=True)
    launch.app_entry(other).write_text("", encoding="utf-8")
    (tmp_path / ".swarmbly").mkdir()
    (tmp_path / ".swarmbly" / "install.json").write_text(json.dumps({"venv": str(other)}), encoding="utf-8")
    assert launch.find_venv(tmp_path) == other


def test_a_running_app_is_opened_not_started_twice(fake_app, monkeypatch, tmp_path):
    opened, started = [], []
    monkeypatch.setattr(launch, "find_venv", lambda root=launch.ROOT: tmp_path)
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch.subprocess, "Popen", lambda *a, **k: started.append(a))
    out = []
    ns = type("A", (), {"data_dir": str(tmp_path), "port": fake_app, "no_browser": False,
                        "no_ollama": True, "background": False, "wait": 5})()
    assert launch.launch(ns, out.append, launch.T["en"]) == 0
    assert opened == [f"http://127.0.0.1:{fake_app}/"] and not started
    assert "already open" in out[0]


def test_status_reads_the_open_health_answer(fake_app, capsys):
    code = launch.main(["--status", "--port", str(fake_app), "--lang", "en"])
    out = capsys.readouterr().out
    assert code == 0 and "version 0.9.0" in out and "abc123def456" in out


def test_a_port_taken_by_another_program_is_reported(monkeypatch, tmp_path):
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    port = s.getsockname()[1]
    monkeypatch.setattr(launch, "find_venv", lambda root=launch.ROOT: tmp_path)
    out = []
    ns = type("A", (), {"data_dir": str(tmp_path), "port": port, "no_browser": True,
                        "no_ollama": True, "background": False, "wait": 2})()
    try:
        assert launch.launch(ns, out.append, launch.T["en"]) == 1
    finally:
        s.close()
    assert "taken" in out[-1]


def test_the_port_comes_from_the_apps_settings(tmp_path):
    (tmp_path / "config.json").write_text(json.dumps({"api": {"port": 8899}}), encoding="utf-8")
    assert launch.configured_port(launch.app_config(tmp_path)) == 8899
    assert launch.configured_port(launch.app_config(tmp_path / "none")) == 8765


def test_ollama_is_left_to_the_app_when_it_starts_it_with_its_settings(monkeypatch):
    monkeypatch.setattr(launch, "ollama_up", lambda timeout=2.0: False)
    out = []
    assert launch.start_ollama(out.append, launch.T["es"], {"ollama": {"autostart": True}}) == "app"
    monkeypatch.setattr(launch, "ollama_binary", lambda: None)
    monkeypatch.setattr(launch, "IS_MAC", False)
    assert launch.start_ollama(out.append, launch.T["es"], {}) == "missing"


def test_root_is_refused_unless_asked():
    if os.name == "nt":
        pytest.skip("POSIX only")
    assert launch.refuses_root(False, euid=0) and not launch.refuses_root(True, euid=0)
    assert not launch.refuses_root(False, euid=501)


def test_both_languages_have_the_same_messages():
    assert set(launch.T["es"]) == set(launch.T["en"])


@pytest.mark.skipif(os.name == "nt", reason="bash script")
def test_launch_sh_without_an_installation_says_how_to_install(tmp_path):
    (tmp_path / "installer").mkdir()
    script = tmp_path / "launch.sh"
    script.write_text((ROOT / "launch.sh").read_text(encoding="utf-8"), encoding="utf-8")
    script.chmod(0o755)
    proc = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                          env={**os.environ, "LANG": "en_US.UTF-8"})
    assert proc.returncode == 1 and "./install.sh" in proc.stdout


def test_the_swarmbly_command_goes_through_the_launcher(tmp_path):
    ctx = install.Ctx.__new__(install.Ctx)
    ctx.venv = tmp_path / ".venv"
    _, text = install._launcher_text(ctx)
    assert "launch.py" in text and str(ctx.py) in text


def test_update_reinstalls_only_the_code(monkeypatch):
    ran = []
    steps = [(k, w, (lambda ctx, k=k: ran.append(k))) for k, w, _ in install.STEPS]
    monkeypatch.setattr(install, "STEPS", steps)
    monkeypatch.setattr(install, "doctor", lambda ctx: 0)
    assert install.main(["--update", "--lang", "en", "--allow-root"]) == 0
    assert ran == list(install.UPDATE_STEPS)
    assert "update" in install.T["es"] and "update" in install.T["en"]
