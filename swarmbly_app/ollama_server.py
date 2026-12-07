"""Ollama, started by Swarmbly with settings the user can see and change.

Settings → Ollama lists Ollama's server settings (environment variables), each
with an explanation and the value Swarmbly suggests for this computer.  The user
may change them, add variables of their own and restart Ollama with them; the
log of the server is shown on the same page.

Swarmbly starts ``ollama serve`` itself only when asked (``ollama.managed``);
an Ollama already running (the menu-bar app on macOS, a service on Linux) is
left alone unless the user asks to replace it.  Nothing here sends anything
off the computer.

Variables and defaults follow docs.ollama.com (FAQ, GPU and context-length
pages, read in December 2026).
"""
from __future__ import annotations

import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

# key, type, group, choices/range, help (es, en)
OPTIONS: list[dict[str, Any]] = [
    {"key": "OLLAMA_CONTEXT_LENGTH", "type": "int", "group": "memory", "range": [2048, 262144],
     "es": "Ventana de contexto por defecto, en tokens. Ollama usa 4096 si no se fija (con menos de "
           "24 GB de VRAM) y recorta en silencio el principio de un prompt más largo. Swarmbly pide el "
           "tamaño que necesita en cada llamada; este valor es el de los demás programas.",
     "en": "Default context window, in tokens. Ollama uses 4096 when unset (below 24 GB of VRAM) and "
           "silently drops the start of a longer prompt. Swarmbly asks for the size it needs on each "
           "call; this value is for other programs."},
    {"key": "OLLAMA_FLASH_ATTENTION", "type": "bool", "group": "memory",
     "es": "Flash Attention: menos memoria cuando el contexto crece. Ollama la activa solo si el equipo "
           "la admite; 1 la fuerza, 0 la apaga.",
     "en": "Flash Attention: less memory as the context grows. Ollama turns it on when the hardware "
           "supports it; 1 forces it, 0 turns it off."},
    {"key": "OLLAMA_KV_CACHE_TYPE", "type": "choice", "group": "memory", "choices": ["f16", "q8_0", "q4_0"],
     "es": "Precisión de la caché de contexto (K/V). f16: la más precisa. q8_0: la mitad de memoria, "
           "casi sin pérdida (recomendada). q4_0: un cuarto de memoria, pierde calidad en contextos "
           "largos. Solo funciona con Flash Attention.",
     "en": "Precision of the context cache (K/V). f16: most precise. q8_0: half the memory, almost no "
           "loss (recommended). q4_0: a quarter of the memory, loses quality on long contexts. Needs "
           "Flash Attention."},
    {"key": "OLLAMA_NUM_PARALLEL", "type": "int", "group": "load", "range": [1, 16],
     "es": "Respuestas a la vez por modelo. Cada una reserva su propio contexto: la memoria crece con "
           "este número × el contexto.",
     "en": "Answers at once per model. Each reserves its own context: memory grows with this number × "
           "the context."},
    {"key": "OLLAMA_MAX_LOADED_MODELS", "type": "int", "group": "load", "range": [1, 8],
     "es": "Modelos cargados a la vez si caben en memoria (por defecto 3 por GPU, 3 en CPU). Swarmbly "
           "usa un modelo de chat y uno de vectores.",
     "en": "Models loaded at once if they fit in memory (default 3 per GPU, 3 on CPU). Swarmbly uses a "
           "chat model and an embedding model."},
    {"key": "OLLAMA_KEEP_ALIVE", "type": "text", "group": "load",
     "es": "Cuánto tiempo queda cargado un modelo sin uso: «5m» (por defecto), «30m», «24h», «-1» "
           "(siempre) o «0» (descargar al terminar).",
     "en": "How long an idle model stays loaded: \"5m\" (default), \"30m\", \"24h\", \"-1\" (always) "
           "or \"0\" (unload when done)."},
    {"key": "OLLAMA_MAX_QUEUE", "type": "int", "group": "load", "range": [1, 4096],
     "es": "Peticiones en cola cuando Ollama está ocupado (512 por defecto); más allá responde «ocupado».",
     "en": "Requests queued while Ollama is busy (512 by default); beyond that it answers \"busy\"."},
    {"key": "OLLAMA_VULKAN", "type": "bool", "group": "gpu",
     "es": "Vulkan: aceleración en GPU AMD e Intel donde ROCm o CUDA no llegan (Windows, Linux). Activa "
           "por defecto cuando el motor Vulkan está instalado; 0 la apaga. No aplica a macOS.",
     "en": "Vulkan: acceleration on AMD and Intel GPUs where ROCm or CUDA do not reach (Windows, Linux). "
           "On by default when the Vulkan backend is installed; 0 turns it off. Not for macOS."},
    {"key": "GGML_VK_VISIBLE_DEVICES", "type": "text", "group": "gpu",
     "es": "GPU Vulkan que Ollama puede usar, por número («1» elige la GPU dedicada cuando también hay "
           "una integrada); «-1» no usa ninguna.",
     "en": "Vulkan GPUs Ollama may use, by number (\"1\" picks the discrete GPU when there is also an "
           "integrated one); \"-1\" uses none."},
    {"key": "CUDA_VISIBLE_DEVICES", "type": "text", "group": "gpu",
     "es": "GPU NVIDIA que Ollama puede usar, separadas por comas (mejor por UUID, de «nvidia-smi -L»); "
           "«-1» obliga a usar la CPU.",
     "en": "NVIDIA GPUs Ollama may use, comma-separated (UUIDs from \"nvidia-smi -L\" are safest); "
           "\"-1\" forces the CPU."},
    {"key": "ROCR_VISIBLE_DEVICES", "type": "text", "group": "gpu",
     "es": "GPU AMD (ROCm) que Ollama puede usar, separadas por comas (Uuid de «rocminfo»); «-1» obliga "
           "a usar la CPU.",
     "en": "AMD (ROCm) GPUs Ollama may use, comma-separated (Uuid from \"rocminfo\"); \"-1\" forces the "
           "CPU."},
    {"key": "HSA_OVERRIDE_GFX_VERSION", "type": "text", "group": "gpu",
     "es": "Para una GPU AMD que ROCm no admite oficialmente: hace que la trate como un modelo cercano "
           "(p. ej. «10.3.0» para una RX 5400/6000). Solo Linux; puede fallar.",
     "en": "For an AMD GPU ROCm does not officially support: treat it as a close model (e.g. \"10.3.0\" "
           "for an RX 5400/6000). Linux only; may fail."},
    {"key": "OLLAMA_LLM_LIBRARY", "type": "text", "group": "gpu",
     "es": "Forzar un motor concreto (experimental): «cpu_avx2», «cpu_avx», «cpu», «cuda_v12», "
           "«rocm_v6»… Vacío: Ollama elige.",
     "en": "Force a specific engine (experimental): \"cpu_avx2\", \"cpu_avx\", \"cpu\", \"cuda_v12\", "
           "\"rocm_v6\"… Empty: Ollama chooses."},
    {"key": "OLLAMA_HOST", "type": "text", "group": "network",
     "es": "Dónde escucha Ollama (127.0.0.1:11434 por defecto). Cambiarlo a 0.0.0.0 lo abre a tu red: "
           "Swarmbly no lo necesita.",
     "en": "Where Ollama listens (127.0.0.1:11434 by default). 0.0.0.0 opens it to your network: "
           "Swarmbly does not need that."},
    {"key": "OLLAMA_MODELS", "type": "text", "group": "network",
     "es": "Carpeta de los modelos (por defecto ~/.ollama/models). Útil para guardarlos en otro disco.",
     "en": "Folder for the models (default ~/.ollama/models). Useful to keep them on another disk."},
    {"key": "OLLAMA_NO_CLOUD", "type": "bool", "group": "network",
     "es": "1 apaga los modelos en la nube de Ollama: todo corre en este computador.",
     "en": "1 turns off Ollama's cloud models: everything runs on this computer."},
    {"key": "OLLAMA_DEBUG", "type": "bool", "group": "debug",
     "es": "Registro detallado (detección de GPU, carga de modelos). Útil para diagnosticar; el registro "
           "crece rápido.",
     "en": "Detailed log (GPU detection, model loading). Useful to diagnose; the log grows fast."},
]
_KEYS = {o["key"] for o in OPTIONS}
_ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
# variables that would change which programs run, never accepted from settings
_FORBIDDEN = re.compile(r"^(PATH|HOME|SHELL|USER|LD_\w+|DYLD_\w+|PYTHON\w*|NODE_\w+|BASH_\w+|ENV|IFS)$")


def system_profile() -> dict[str, Any]:
    """What matters for Ollama on this computer: OS, chip, memory, GPUs seen."""
    system = platform.system()
    machine = platform.machine().lower()
    memory_gb = 0.0
    try:
        import psutil
        memory_gb = round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        pass
    gpus: list[str] = []
    if system == "Darwin":
        accel = "metal" if machine in ("arm64", "aarch64") else "cpu"
    else:
        accel = "cpu"
        if shutil.which("nvidia-smi"):
            accel = "cuda"
            gpus.append("nvidia")
        if Path("/dev/kfd").exists() or shutil.which("rocminfo"):
            accel = "rocm" if accel == "cpu" else accel
            gpus.append("amd")
        if system == "Windows" and accel == "cpu":
            accel = "vulkan"
    return {"os": system, "machine": machine, "memory_gb": memory_gb, "accelerator": accel,
            "gpus": gpus}


def suggested(profile: dict[str, Any] | None = None) -> dict[str, str]:
    """The settings Swarmbly starts Ollama with on this computer."""
    p = profile or system_profile()
    mem = float(p.get("memory_gb") or 0)
    out = {"OLLAMA_KEEP_ALIVE": "30m", "OLLAMA_NUM_PARALLEL": "1",
           "OLLAMA_CONTEXT_LENGTH": "16384" if mem >= 30 else "8192"}
    if p.get("accelerator") in ("metal", "cuda", "rocm", "vulkan"):
        out.update({"OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"})
    if p.get("accelerator") == "cpu":
        out["OLLAMA_MAX_LOADED_MODELS"] = "2"
    return out


def notes(profile: dict[str, Any], lang: str = "es") -> list[str]:
    """Plain-language facts about acceleration on this computer."""
    es = str(lang).startswith("es")
    acc = profile.get("accelerator")
    out = []
    if profile.get("os") == "Darwin" and acc == "cpu":
        out.append("En un Mac con Intel, Ollama no usa la GPU (tampoco una AMD Radeon): los modelos "
                   "corren en el procesador. Elige modelos de 7B o menos." if es else
                   "On an Intel Mac, Ollama does not use the GPU (an AMD Radeon included): models run on "
                   "the processor. Prefer models of 7B or smaller.")
    if acc == "metal":
        out.append("Chip Apple: Ollama usa la GPU por Metal y la memoria unificada." if es else
                   "Apple chip: Ollama uses the GPU through Metal and unified memory.")
    if acc == "rocm":
        out.append("GPU AMD con ROCm: necesita el controlador ROCm 7. Si tu tarjeta no está en la lista "
                   "de Ollama, prueba HSA_OVERRIDE_GFX_VERSION o Vulkan." if es else
                   "AMD GPU with ROCm: needs the ROCm 7 driver. If your card is not on Ollama's list, try "
                   "HSA_OVERRIDE_GFX_VERSION or Vulkan.")
    if acc == "vulkan":
        out.append("Windows sin GPU NVIDIA: Ollama puede acelerar GPU AMD e Intel con Vulkan." if es else
                   "Windows without an NVIDIA GPU: Ollama can accelerate AMD and Intel GPUs with Vulkan.")
    if acc == "cuda":
        out.append("GPU NVIDIA: Ollama usa CUDA (capacidad de cómputo 5.0 o más, controlador 550 o más)."
                   if es else "NVIDIA GPU: Ollama uses CUDA (compute capability 5.0+, driver 550+).")
    return out


def clean_env(values: dict[str, Any], extra: list[str] | None = None) -> tuple[dict[str, str], list[str]]:
    """Validated environment: catalog keys and the user's own NAME=value lines."""
    env: dict[str, str] = {}
    problems: list[str] = []
    for key, value in (values or {}).items():
        if key not in _KEYS:
            problems.append(f"{key}: not an Ollama setting")
            continue
        text = str(value if value is not None else "").strip()
        if text == "":
            continue
        if "\n" in text or len(text) > 500:
            problems.append(f"{key}: invalid value")
            continue
        env[key] = text
    for line in extra or []:
        line = str(line).strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.partition("=")
        name = name.strip()
        if not sep or not _ENV_NAME.match(name) or _FORBIDDEN.match(name):
            problems.append(f"{line[:60]}: use NAME=value with a plain variable name")
            continue
        if "\n" in value or len(value) > 500:
            problems.append(f"{name}: invalid value")
            continue
        env[name] = value.strip()
    return env, problems


def ollama_binary(configured: str = "") -> str:
    if configured and Path(configured).is_file():
        return configured
    found = shutil.which("ollama")
    if found:
        return found
    for path in ("/usr/local/bin/ollama", "/opt/homebrew/bin/ollama",
                 "/Applications/Ollama.app/Contents/Resources/ollama",
                 str(Path.home() / "AppData/Local/Programs/Ollama/ollama.exe")):
        if Path(path).is_file():
            return path
    return ""


def external_log_hint() -> tuple[Path | None, list[str] | None]:
    """Where an Ollama that Swarmbly did not start writes its log."""
    system = platform.system()
    if system == "Darwin":
        return Path.home() / ".ollama" / "logs" / "server.log", None
    if system == "Windows":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Ollama" / "server.log", None
    return None, ["journalctl", "-u", "ollama", "--no-pager", "-n", "{n}"]


def tail(path: Path, lines: int) -> list[str]:
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 400_000))
            data = fh.read().decode("utf-8", "replace")
    except OSError:
        return []
    return data.splitlines()[-lines:]


class OllamaServer:
    """Start, stop and inspect ``ollama serve`` for Swarmbly."""

    def __init__(self, logs_dir: Path, get_config: Callable[[], dict[str, Any]],
                 reachable: Callable[[], bool]):
        self.log_path = Path(logs_dir) / "ollama-serve.log"
        self.get_config = get_config
        self.reachable = reachable
        self.proc: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self.last_error = ""

    # -- state ------------------------------------------------------------------------
    def settings(self) -> dict[str, Any]:
        return self.get_config().get("ollama") or {}

    def effective_env(self) -> tuple[dict[str, str], list[str]]:
        cfg = self.settings()
        values = dict(suggested())
        values.update({k: v for k, v in (cfg.get("env") or {}).items()})
        # a setting the user cleared on purpose stays cleared
        for key in cfg.get("cleared") or []:
            values.pop(key, None)
        return clean_env(values, cfg.get("extra_env") or [])

    def managed_running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def status(self, lang: str = "es") -> dict[str, Any]:
        profile = system_profile()
        env, problems = self.effective_env()
        cfg = self.settings()
        return {
            "binary": ollama_binary(str(cfg.get("binary") or "")),
            "configured_binary": str(cfg.get("binary") or ""),
            "running": bool(self.reachable()),
            "managed": self.managed_running(),
            "pid": self.proc.pid if self.managed_running() else None,
            "autostart": bool(cfg.get("autostart")),
            "profile": profile,
            "notes": notes(profile, lang),
            "suggested": suggested(profile),
            "values": {k: v for k, v in (cfg.get("env") or {}).items()},
            "cleared": list(cfg.get("cleared") or []),
            "extra_env": list(cfg.get("extra_env") or []),
            "effective": env,
            "problems": problems,
            "options": [{k: o[k] for k in o if k not in ("es", "en")} | {"help": o["es" if str(lang).startswith("es") else "en"]}
                        for o in OPTIONS],
            "log": str(self.log_path),
            "last_error": self.last_error,
        }

    # -- start and stop ---------------------------------------------------------------
    def start(self, replace: bool = False, wait_s: float = 25.0) -> dict[str, Any]:
        with self._lock:
            binary = ollama_binary(str(self.settings().get("binary") or ""))
            if not binary:
                self.last_error = "ollama_not_found"
                return {"ok": False, "reason": "ollama_not_found"}
            if self.managed_running():
                self._stop_managed()
            elif self.reachable():
                if not replace:
                    return {"ok": False, "reason": "external_running"}
                stopped = stop_external()
                if not stopped["ok"]:
                    self.last_error = stopped.get("reason", "")
                    return stopped
            env_vars, problems = self.effective_env()
            env = dict(os.environ)
            env.update(env_vars)
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            log = open(self.log_path, "ab")
            log.write(f"\n==== Swarmbly started ollama serve {time.strftime('%Y-%m-%d %H:%M:%S')} "
                      f"with {', '.join(f'{k}={v}' for k, v in sorted(env_vars.items())) or 'defaults'}\n"
                      .encode("utf-8"))
            log.flush()
            kwargs: dict[str, Any] = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            else:
                kwargs["start_new_session"] = True
            try:
                self.proc = subprocess.Popen([binary, "serve"], env=env, stdout=log, stderr=log,
                                             stdin=subprocess.DEVNULL, **kwargs)
            except OSError as exc:
                self.last_error = f"start_failed: {exc}"
                return {"ok": False, "reason": "start_failed", "detail": str(exc)}
            finally:
                log.close()
        deadline = time.monotonic() + wait_s
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                self.last_error = "exited"
                return {"ok": False, "reason": "exited", "code": self.proc.returncode,
                        "log": tail(self.log_path, 30)}
            if self.reachable():
                self.last_error = ""
                return {"ok": True, "pid": self.proc.pid, "env": env_vars, "problems": problems}
            time.sleep(0.5)
        self.last_error = "not_reachable"
        return {"ok": False, "reason": "not_reachable", "log": tail(self.log_path, 30)}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            if not self.managed_running():
                return {"ok": False, "reason": "not_managed"}
            self._stop_managed()
            return {"ok": True}

    def _stop_managed(self) -> None:
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            if sys.platform == "win32":
                proc.terminate()
            else:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    # -- log ----------------------------------------------------------------------------
    def log(self, lines: int = 200) -> dict[str, Any]:
        lines = max(10, min(int(lines or 200), 2000))
        if self.managed_running() or (self.log_path.exists() and not self.reachable()):
            return {"source": str(self.log_path), "lines": tail(self.log_path, lines)}
        path, command = external_log_hint()
        if path is not None:
            return {"source": str(path), "lines": tail(path, lines)}
        try:
            cmd = [part.replace("{n}", str(lines)) for part in command or []]
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
            return {"source": " ".join(cmd), "lines": out.splitlines()[-lines:]}
        except Exception as exc:
            return {"source": "journalctl", "lines": [], "error": type(exc).__name__}


def stop_external() -> dict[str, Any]:
    """Stop an Ollama this user started outside Swarmbly (never a system service)."""
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.run(["osascript", "-e", 'quit app "Ollama"'], capture_output=True, timeout=10)
            subprocess.run(["pkill", "-U", str(os.getuid()), "-f", "ollama serve"],
                           capture_output=True, timeout=5)
        elif system == "Windows":
            for image in ("ollama app.exe", "ollama.exe"):
                subprocess.run(["taskkill", "/IM", image, "/F"], capture_output=True, timeout=10)
        else:
            active = subprocess.run(["systemctl", "is-active", "--quiet", "ollama"],
                                    capture_output=True, timeout=5).returncode == 0
            if active:
                return {"ok": False, "reason": "system_service",
                        "detail": "sudo systemctl stop ollama && sudo systemctl disable ollama"}
            subprocess.run(["pkill", "-U", str(os.getuid()), "-f", "ollama serve"],
                           capture_output=True, timeout=5)
    except Exception as exc:
        return {"ok": False, "reason": "stop_failed", "detail": str(exc)}
    time.sleep(2.0)
    return {"ok": True}
