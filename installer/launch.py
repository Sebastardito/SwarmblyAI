"""Swarmbly AI launcher: start what is needed and open the App.

    ./launch.sh                 start Ollama if it is not running, start the
                                App, open the browser when it answers
    ./launch.sh --background    the same, detached; the log goes to .swarmbly/logs/app.log
    ./launch.sh --status        is it running, on which port, with which model server
    ./launch.sh --stop          stop the App started in the background
    ./launch.sh --logs          the last lines of the background log
    ./launch.sh doctor          check the installation (installer --doctor)

Run with the Python of the installed environment (``launch.sh`` finds it).
Standard library only. Nothing is installed or downloaded here: a missing
installation is reported with the command that makes it.

What it does, in order:

1. Refuses to run as root (the App's data would belong to root).
2. Finds the installation (``.swarmbly/install.json`` or ``.venv``).
3. If an App already answers on the port, only opens the browser: a second
   App on the same data folder would share one database.
4. Starts the model server when none answers: the Ollama app on macOS, else
   ``ollama serve`` with its log in ``.swarmbly/logs/ollama.log``. When the
   user asked the App to start Ollama with their own settings (Settings →
   Ollama → start with Swarmbly), the App does it instead.
5. Starts ``swarmbly-app headless`` and opens the browser once
   ``/api/health`` answers (before, the browser opened on a page that was not
   there yet).
"""
from __future__ import annotations

import argparse
import json
import locale
import os
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / ".swarmbly"
RUN = STATE / "run"
LOGS = STATE / "logs"
PIDFILE = RUN / "app.pid"
APP_LOG = LOGS / "app.log"
OLLAMA_LOG = LOGS / "ollama.log"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
DEFAULT_PORT = 8765
OLLAMA = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
OLLAMA = OLLAMA if OLLAMA.startswith("http") else "http://" + OLLAMA

T = {
    "es": {
        "root": "No abras Swarmbly con sudo ni como root: sus datos quedarían a nombre de root. "
                "Ábrelo como tu usuario:  ./launch.sh",
        "no_install": "Swarmbly no está instalado en esta carpeta. Instálalo primero:  ./install.sh",
        "running": "Swarmbly ya está abierto en {url}.",
        "running_status": "Swarmbly está abierto en {url} (versión {version}, nodo {node}).",
        "not_running": "Swarmbly no está abierto (puerto {port}).",
        "ollama_ok": "Servidor de modelos: Ollama responde en {url}.",
        "ollama_down": "Servidor de modelos: Ollama no responde en {url}.",
        "ollama_starting": "Iniciando Ollama…",
        "ollama_started": "Ollama listo.",
        "ollama_app_will": "Ollama lo inicia la App con tus ajustes (Ajustes → Ollama).",
        "ollama_missing": "No se encontró Ollama: la App abrirá, pero no podrá responder hasta "
                          "que lo instales (./install.sh, paso Ollama) o configures otro servidor de modelos.",
        "ollama_slow": "Ollama no respondió a tiempo; la App lo seguirá esperando. Registro: {log}",
        "starting": "Iniciando Swarmbly en {url} …",
        "ready": "Swarmbly listo en {url}  (Ctrl+C para cerrarlo)",
        "ready_bg": "Swarmbly listo en {url}, en segundo plano. Cerrar:  ./launch.sh --stop   Registro: {log}",
        "not_ready": "Swarmbly no respondió en {s} s. Mira el registro: {log}",
        "exited": "Swarmbly se cerró (código {code}). Registro: {log}",
        "stopped": "Swarmbly cerrado.",
        "nothing_to_stop": "No hay un Swarmbly iniciado en segundo plano por este lanzador.",
        "no_log": "Todavía no hay registro en {log}.",
        "port_taken": "El puerto {port} está ocupado por otro programa. Usa otro:  ./launch.sh --port 8766",
    },
    "en": {
        "root": "Do not open Swarmbly with sudo or as root: its data would belong to root. "
                "Open it as your user:  ./launch.sh",
        "no_install": "Swarmbly is not installed in this folder. Install it first:  ./install.sh",
        "running": "Swarmbly is already open at {url}.",
        "running_status": "Swarmbly is open at {url} (version {version}, node {node}).",
        "not_running": "Swarmbly is not open (port {port}).",
        "ollama_ok": "Model server: Ollama answers at {url}.",
        "ollama_down": "Model server: Ollama does not answer at {url}.",
        "ollama_starting": "Starting Ollama…",
        "ollama_started": "Ollama ready.",
        "ollama_app_will": "The App starts Ollama with your settings (Settings → Ollama).",
        "ollama_missing": "Ollama was not found: the App will open but cannot answer until you "
                          "install it (./install.sh, Ollama step) or set up another model server.",
        "ollama_slow": "Ollama did not answer in time; the App will keep waiting for it. Log: {log}",
        "starting": "Starting Swarmbly at {url} …",
        "ready": "Swarmbly ready at {url}  (Ctrl+C to close it)",
        "ready_bg": "Swarmbly ready at {url}, in the background. Close:  ./launch.sh --stop   Log: {log}",
        "not_ready": "Swarmbly did not answer within {s} s. See the log: {log}",
        "exited": "Swarmbly closed (code {code}). Log: {log}",
        "stopped": "Swarmbly closed.",
        "nothing_to_stop": "No Swarmbly started in the background by this launcher.",
        "no_log": "No log yet at {log}.",
        "port_taken": "Port {port} is taken by another program. Use another:  ./launch.sh --port 8766",
    },
}


def pick_lang(arg: str | None = None) -> str:
    if arg in ("es", "en"):
        return arg
    for value in (os.environ.get("LC_ALL"), os.environ.get("LANG"), locale.getlocale()[0]):
        if value:
            return "es" if value.lower().startswith("es") else "en"
    return "en"


# ---------------------------------------------------------------------------
# Installation and data folder
# ---------------------------------------------------------------------------

def find_venv(root: Path = ROOT) -> Path | None:
    """The environment the installer made: recorded in install.json, else .venv."""
    try:
        info = json.loads((root / ".swarmbly" / "install.json").read_text(encoding="utf-8"))
        venv = Path(info.get("venv") or "")
        if venv and app_entry(venv).exists():
            return venv
    except (OSError, ValueError):
        pass
    for name in (".venv", ".venv.nosync"):
        venv = root / name
        if app_entry(venv).exists():
            return venv
    return None


def app_entry(venv: Path) -> Path:
    return venv / ("Scripts/swarmbly-app.exe" if IS_WIN else "bin/swarmbly-app")


def data_dir() -> Path:
    """The App's data folder (the same rule as ``swarmbly_app.paths``)."""
    try:
        from swarmbly_app.paths import default_data_dir
        return default_data_dir()
    except Exception:
        pass
    override = os.environ.get("SWARMBLY_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if IS_MAC:
        return Path.home() / "Library" / "Application Support" / "Swarmbly"
    if IS_WIN:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Swarmbly"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "swarmbly"


def app_config(data: Path) -> dict:
    try:
        cfg = json.loads((data / "config.json").read_text(encoding="utf-8"))
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def configured_port(cfg: dict) -> int:
    try:
        return int((cfg.get("api") or {}).get("port") or DEFAULT_PORT)
    except (TypeError, ValueError):
        return DEFAULT_PORT


# ---------------------------------------------------------------------------
# Probes
# ---------------------------------------------------------------------------

def http_json(url: str, timeout: float = 2.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 (this computer)
        return json.loads(r.read().decode("utf-8"))


def app_health(port: int, timeout: float = 2.0) -> dict | None:
    """The App's open health answer, or None when no Swarmbly answers."""
    try:
        data = http_json(f"http://127.0.0.1:{port}/api/health", timeout)
    except Exception:
        return None
    return data if isinstance(data, dict) and "node_id" in data else None


def port_free(port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) != 0


def ollama_up(timeout: float = 2.0) -> bool:
    try:
        http_json(f"{OLLAMA}/api/tags", timeout)
        return True
    except Exception:
        return False


def ollama_binary() -> str | None:
    import shutil
    found = shutil.which("ollama")
    if found:
        return found
    for p in ("/usr/local/bin/ollama", "/opt/homebrew/bin/ollama",
              "/Applications/Ollama.app/Contents/Resources/ollama",
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")):
        if os.path.exists(p):
            return p
    return None


def wait_for(check, seconds: float, step: float = 0.5) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(step)
    return check()


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

def start_ollama(say, t: dict, cfg: dict) -> str:
    """'up', 'app' (the App starts it with the user's settings), 'started',
    'slow' or 'missing'."""
    if ollama_up():
        say(t["ollama_ok"].format(url=OLLAMA))
        return "up"
    if (cfg.get("ollama") or {}).get("autostart"):
        say(t["ollama_app_will"])
        return "app"
    binary = ollama_binary()
    mac_app = Path("/Applications/Ollama.app")
    if not binary and not (IS_MAC and mac_app.exists()):
        say(t["ollama_missing"])
        return "missing"
    say(t["ollama_starting"])
    LOGS.mkdir(parents=True, exist_ok=True)
    if IS_MAC and mac_app.exists():
        subprocess.run(["open", "-g", "-a", "Ollama"], check=False)
    else:
        with open(OLLAMA_LOG, "ab") as log:
            kwargs = {"creationflags": 0x00000008} if IS_WIN else {"start_new_session": True}
            subprocess.Popen([binary, "serve"], stdout=log, stderr=subprocess.STDOUT,  # noqa: S603
                             stdin=subprocess.DEVNULL, **kwargs)
    if wait_for(ollama_up, 30):
        say(t["ollama_started"])
        return "started"
    say(t["ollama_slow"].format(log=OLLAMA_LOG))
    return "slow"


def read_pid() -> int | None:
    try:
        return int(PIDFILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def pid_alive(pid: int) -> bool:
    if IS_WIN:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True)
        return str(pid) in out.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop(say, t: dict) -> int:
    pid = read_pid()
    if not pid or not pid_alive(pid):
        PIDFILE.unlink(missing_ok=True)
        say(t["nothing_to_stop"])
        return 0
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T"], capture_output=True)
    else:
        os.kill(pid, signal.SIGINT)          # the App closes its database and P2P cleanly
    if not wait_for(lambda: not pid_alive(pid), 15):
        if IS_WIN:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            os.kill(pid, signal.SIGTERM)
        wait_for(lambda: not pid_alive(pid), 5)
    PIDFILE.unlink(missing_ok=True)
    say(t["stopped"])
    return 0


def tail(path: Path, lines: int = 80) -> list[str]:
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 64_000))
            return fh.read().decode("utf-8", "replace").splitlines()[-lines:]
    except OSError:
        return []


def launch(args, say, t: dict) -> int:
    venv = find_venv()
    if venv is None:
        say(t["no_install"])
        return 1
    data = Path(args.data_dir).expanduser() if args.data_dir else data_dir()
    cfg = app_config(data)
    port = args.port or configured_port(cfg)
    url = f"http://127.0.0.1:{port}/"
    if app_health(port):
        say(t["running"].format(url=url))
        if not args.no_browser:
            webbrowser.open(url)
        return 0
    if not port_free(port):
        say(t["port_taken"].format(port=port))
        return 1
    if not args.no_ollama:
        start_ollama(say, t, cfg)
    cmd = [str(app_entry(venv)), "headless", "--port", str(port)]
    if args.data_dir:
        cmd += ["--data-dir", str(data)]
    say(t["starting"].format(url=url))
    LOGS.mkdir(parents=True, exist_ok=True)
    RUN.mkdir(parents=True, exist_ok=True)
    if args.background:
        log = open(APP_LOG, "ab")
        kwargs = {"creationflags": 0x00000008 | 0x00000200} if IS_WIN else {"start_new_session": True}
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,  # noqa: S603
                                stdin=subprocess.DEVNULL, **kwargs)
        PIDFILE.write_text(str(proc.pid), encoding="utf-8")
        if not wait_for(lambda: app_health(port, 1.0) is not None or proc.poll() is not None,
                        args.wait):
            say(t["not_ready"].format(s=args.wait, log=APP_LOG))
            return 1
        if proc.poll() is not None:
            say(t["exited"].format(code=proc.returncode, log=APP_LOG))
            PIDFILE.unlink(missing_ok=True)
            return 1
        say(t["ready_bg"].format(url=url, log=APP_LOG))
        if not args.no_browser:
            webbrowser.open(url)
        return 0
    # in the foreground: the App's output stays in this terminal
    proc = subprocess.Popen(cmd)  # noqa: S603
    PIDFILE.write_text(str(proc.pid), encoding="utf-8")
    try:
        if wait_for(lambda: app_health(port, 1.0) is not None or proc.poll() is not None, args.wait) \
                and proc.poll() is None:
            say(t["ready"].format(url=url))
            if not args.no_browser:
                webbrowser.open(url)
        elif proc.poll() is None:
            say(t["not_ready"].format(s=args.wait, log="(terminal)"))
        return proc.wait()
    except KeyboardInterrupt:
        if proc.poll() is None:
            try:
                proc.send_signal(signal.SIGINT if not IS_WIN else signal.CTRL_BREAK_EVENT)
                proc.wait(timeout=15)
            except Exception:
                proc.terminate()
        return 130
    finally:
        if read_pid() == proc.pid:
            PIDFILE.unlink(missing_ok=True)


def status(args, say, t: dict) -> int:
    data = Path(args.data_dir).expanduser() if args.data_dir else data_dir()
    port = args.port or configured_port(app_config(data))
    health = app_health(port)
    if health:
        say(t["running_status"].format(url=f"http://127.0.0.1:{port}/",
                                       version=health.get("version", "?"),
                                       node=str(health.get("node_id", "?"))[:12]))
    else:
        say(t["not_running"].format(port=port))
    say((t["ollama_ok"] if ollama_up() else t["ollama_down"]).format(url=OLLAMA))
    return 0 if health else 3


def refuses_root(allow: bool, euid: int | None = None) -> bool:
    if IS_WIN or allow:
        return False
    return (os.geteuid() if euid is None else euid) == 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="launch", description="Start Swarmbly AI and open it")
    ap.add_argument("command", nargs="?", default="start", choices=["start", "doctor"],
                    help="start (default) | doctor: check the installation")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true", help="is Swarmbly running")
    g.add_argument("--stop", action="store_true", help="stop the App started with --background")
    g.add_argument("--logs", action="store_true", help="last lines of the background log")
    ap.add_argument("--background", action="store_true", help="run detached; log in .swarmbly/logs")
    ap.add_argument("--port", type=int, help="App port (default: the App's setting, else 8765)")
    ap.add_argument("--data-dir", help="the App's data folder (default: the per-OS folder)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ap.add_argument("--no-ollama", action="store_true", help="do not start Ollama")
    ap.add_argument("--wait", type=float, default=90.0, help="seconds to wait for the App (90)")
    ap.add_argument("--lang", choices=["es", "en"])
    ap.add_argument("--allow-root", action="store_true", help="on purpose (containers)")
    args = ap.parse_args(argv)
    t = T[pick_lang(args.lang)]

    def say(text: str) -> None:
        print(text, flush=True)

    if args.command == "doctor":
        return subprocess.call([sys.executable, str(ROOT / "installer" / "install.py"), "--doctor"]
                               + (["--lang", args.lang] if args.lang else []))
    if args.logs:
        lines = tail(APP_LOG)
        if not lines:
            say(t["no_log"].format(log=APP_LOG))
        for line in lines:
            say(line)
        return 0
    if args.status:
        return status(args, say, t)
    if args.stop:
        return stop(say, t)
    if refuses_root(args.allow_root):
        say(t["root"])
        return 1
    return launch(args, say, t)


if __name__ == "__main__":
    sys.exit(main())
