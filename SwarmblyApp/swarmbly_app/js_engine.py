"""A JavaScript engine for the few pages that are empty without one.

Most pages a search finds are plain HTML and are read without any of this.
Some sites build their text with JavaScript; for those the reader can ask a
headless engine for the rendered HTML:

* **Obscura** (Apache-2.0, a single Rust binary of about 70 MB) when the user
  installed it and gave its path, or it is on the PATH:
  ``obscura fetch URL --dump html``.
* **The Chrome, Chromium, Edge or Brave already on this computer**:
  ``--headless=new --dump-dom URL``, with a throw-away profile.

Nothing is downloaded by Swarmbly, and nothing runs until a page needs it.
The engines run as they come: no stealth mode, no hiding that the browser is
automated. A page that refuses automated visitors stays unread.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

_CHROME_MAC = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]
_CHROME_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "brave-browser", "chrome"]
_CHROME_WIN = [
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
]


def _runnable(path: str) -> bool:
    return bool(path) and Path(path).is_file() and os.access(path, os.X_OK)


def find_obscura(configured: str = "") -> str:
    if configured:
        return configured if _runnable(configured) and Path(configured).name.lower().startswith(
            "obscura") else ""
    return shutil.which("obscura") or ""


def find_chrome() -> str:
    system = platform.system()
    if system == "Darwin":
        for p in _CHROME_MAC:
            if _runnable(p):
                return p
    if system == "Windows":
        for p in _CHROME_WIN:
            p = os.path.expandvars(p)
            if Path(p).is_file():
                return p
    for name in _CHROME_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return ""


def detect(cfg: dict[str, Any]) -> dict[str, Any]:
    """What would render a page: the setting ``js_engine`` is "auto" (Obscura,
    else this computer's Chrome), "obscura", "chrome" or "off"."""
    mode = str(cfg.get("js_engine", "auto") or "auto")
    obscura = find_obscura(str(cfg.get("obscura_binary") or ""))
    chrome = find_chrome() if mode in ("auto", "chrome") else ""
    if mode == "off":
        chosen = ("", "")
    elif mode == "obscura":
        chosen = ("obscura", obscura) if obscura else ("", "")
    elif mode == "chrome":
        chosen = ("chrome", chrome) if chrome else ("", "")
    else:
        chosen = ("obscura", obscura) if obscura else ("chrome", chrome) if chrome else ("", "")
    return {"mode": mode, "engine": chosen[0], "binary": chosen[1],
            "obscura": obscura, "chrome": chrome}


def _run(cmd: list[str], timeout: float) -> str:
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False,  # noqa: S603
                          stdin=subprocess.DEVNULL)
    if proc.returncode != 0 and not proc.stdout:
        raise RuntimeError((proc.stderr or b"")[-300:].decode("utf-8", "replace") or "engine failed")
    return proc.stdout.decode("utf-8", "replace")


def renderer(cfg: dict[str, Any]) -> Callable[[str, float], str] | None:
    """A function url → rendered HTML, or None when no engine is available."""
    found = detect(cfg)
    engine, binary = found["engine"], found["binary"]
    if not engine:
        return None
    if engine == "obscura":
        def obscura(url: str, timeout: float) -> str:
            return _run([binary, "fetch", url, "--dump", "html", "--wait-until", "networkidle0",
                         "--timeout", str(int(max(5, timeout - 3)))], timeout)
        return obscura

    from .web_reader import USER_AGENT

    def chrome(url: str, timeout: float) -> str:
        with tempfile.TemporaryDirectory(prefix="swarmbly-js-") as profile:
            return _run([binary, "--headless=new", "--disable-gpu", "--no-first-run",
                         "--no-default-browser-check", "--disable-extensions",
                         "--disable-background-networking", "--disable-sync",
                         "--mute-audio", f"--user-data-dir={profile}",
                         f"--user-agent={USER_AGENT}", "--virtual-time-budget=8000",
                         "--dump-dom", url], timeout)
    return chrome
