"""Settings → Ollama: validated settings, a managed ``ollama serve`` and its log.

A fake ``ollama`` script stands in for the real one: it writes the settings it
received to its output (the log) and waits, as a server would."""
from __future__ import annotations

import os
import stat
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from swarmbly_app import ollama_server as osrv
from swarmbly_app.api import create_app

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX fake binary")


def _client(app_state):
    app = create_app(app_state)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    client.headers["X-Swarmbly-Token"] = app.state.guard.token
    return client


def _fake_ollama(tmp_path: Path) -> Path:
    script = tmp_path / "ollama"
    script.write_text("#!/bin/sh\n"
                      "echo \"fake serve $1 ctx=$OLLAMA_CONTEXT_LENGTH kv=$OLLAMA_KV_CACHE_TYPE "
                      "mine=$MY_SETTING\"\n"
                      "exec sleep 30\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def test_settings_are_validated():
    env, problems = osrv.clean_env({"OLLAMA_KV_CACHE_TYPE": "q8_0", "OLLAMA_DEBUG": ""},
                                   ["MY_SETTING=1", "PATH=/tmp", "LD_PRELOAD=x.so",
                                    "bad name=1", "# a comment"])
    assert env == {"OLLAMA_KV_CACHE_TYPE": "q8_0", "MY_SETTING": "1"}
    assert len(problems) == 3
    _, problems = osrv.clean_env({"SHELL_OUT": "1"})
    assert problems == ["SHELL_OUT: not an Ollama setting"]


def test_suggestions_and_notes_follow_the_computer():
    mac_intel = {"os": "Darwin", "machine": "x86_64", "memory_gb": 32, "accelerator": "cpu"}
    apple = {"os": "Darwin", "machine": "arm64", "memory_gb": 64, "accelerator": "metal"}
    assert "OLLAMA_FLASH_ATTENTION" not in osrv.suggested(mac_intel)
    assert osrv.suggested(apple)["OLLAMA_KV_CACHE_TYPE"] == "q8_0"
    assert osrv.suggested(apple)["OLLAMA_CONTEXT_LENGTH"] == "16384"
    assert any("Intel" in n for n in osrv.notes(mac_intel, "es"))
    keys = {o["key"] for o in osrv.OPTIONS}
    assert {"OLLAMA_VULKAN", "HSA_OVERRIDE_GFX_VERSION", "ROCR_VISIBLE_DEVICES",
            "CUDA_VISIBLE_DEVICES", "OLLAMA_CONTEXT_LENGTH"} <= keys
    assert all(o["es"] and o["en"] for o in osrv.OPTIONS)


def test_save_restart_log_and_stop(app_state, tmp_path, monkeypatch):
    fake = _fake_ollama(tmp_path)
    up = {"value": False}
    srv = app_state.ollama_server
    monkeypatch.setattr(srv, "reachable", lambda: up["value"] or srv.managed_running())
    client = _client(app_state)

    status = client.get("/api/ollama/server").json()
    assert status["options"] and status["running"] is False

    res = client.put("/api/ollama/server/settings", json={
        "values": {"OLLAMA_KV_CACHE_TYPE": "q4_0"}, "extra_env": ["MY_SETTING=hola"],
        "cleared": ["OLLAMA_CONTEXT_LENGTH"], "autostart": True})
    assert res.status_code == 200, res.text
    eff = res.json()["effective"]
    assert eff["OLLAMA_KV_CACHE_TYPE"] == "q4_0" and eff["MY_SETTING"] == "hola"
    assert "OLLAMA_CONTEXT_LENGTH" not in eff
    # a value removed later is really gone (the settings are replaced, not merged)
    res = client.put("/api/ollama/server/settings", json={"values": {}, "extra_env": []})
    assert "MY_SETTING" not in res.json()["effective"]
    assert res.json()["values"] == {}

    client.put("/api/ollama/server/settings", json={
        "values": {"OLLAMA_CONTEXT_LENGTH": "12288"}, "extra_env": ["MY_SETTING=hola"]})
    app_state.config.update({"ollama.binary": str(fake)})
    res = client.post("/api/ollama/server/restart", json={}).json()
    assert res["ok"] is True and res["status"]["managed"] is True
    deadline = time.monotonic() + 5
    lines: list[str] = []
    while time.monotonic() < deadline:
        lines = client.get("/api/ollama/server/log?lines=50").json()["lines"]
        if any("fake serve" in line for line in lines):
            break
        time.sleep(0.1)
    assert any("fake serve serve ctx=12288" in line and "mine=hola" in line for line in lines)
    assert any("Swarmbly started ollama serve" in line for line in lines)
    assert client.post("/api/ollama/server/stop").json()["ok"] is True
    assert srv.managed_running() is False


def test_a_running_ollama_is_not_replaced_without_asking(app_state, tmp_path, monkeypatch):
    fake = _fake_ollama(tmp_path)
    app_state.config.update({"ollama.binary": str(fake)})
    srv = app_state.ollama_server
    monkeypatch.setattr(srv, "reachable", lambda: True)
    called = []
    monkeypatch.setattr(osrv, "stop_external", lambda: called.append(1) or {"ok": False,
                                                                           "reason": "system_service"})
    client = _client(app_state)
    res = client.post("/api/ollama/server/restart", json={}).json()
    assert res["ok"] is False and res["reason"] == "external_running" and not called
    res = client.post("/api/ollama/server/restart", json={"replace": True}).json()
    assert res["reason"] == "system_service" and called


def test_bad_settings_are_refused_by_the_api(app_state):
    client = _client(app_state)
    res = client.put("/api/ollama/server/settings", json={"values": {}, "extra_env": ["PATH=/x"]})
    assert res.status_code == 400
    assert os.environ.get("PATH") != "/x"
