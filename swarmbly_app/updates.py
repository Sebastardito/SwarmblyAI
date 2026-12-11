# SPDX-License-Identifier: AGPL-3.0-only
"""Opt-in update notice: one public release check, nothing about the user.

The App is distributed as a GitHub release. If — and only if — the user turns
this on, the service asks the *public* releases API for the latest release of
the official repository, shows a banner with its version and release-notes
link, and can download an asset the user explicitly picks. It never installs,
executes or opens anything, and it never sends an identifier, a node id, a
token, a prompt or telemetry.

Every request passes through :mod:`swarmbly_app.egress` as a third-party
destination and the resulting receipt (host, class, kind, outcome) is kept in
a small local ring and logged. The release JSON is parsed defensively; a
download is written next to the data directory only after its SHA-256 matches
the release's ``SHA256SUMS``. A release without a checksum entry is refused.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import re
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Iterator

from . import egress

log = logging.getLogger("swarmbly.updates")

DEFAULT_API_URL = ("https://api.github.com/repos/Sebastardito/SwarmblyApp/"
                   "releases/latest")
DEFAULT_NOTES_URL = ("https://github.com/Sebastardito/SwarmblyApp/"
                     "releases/tag/{tag}")
MAX_RELEASE_BYTES = 1024 * 1024
MAX_CHECKSUM_BYTES = 256 * 1024
MAX_DOWNLOAD_BYTES = 2 * 1024 ** 3
_RECEIPT_LIMIT = 20

# "0.9.0-beta.1" (SemVer) and "0.9.0b1" (PEP 440, the package version)
_VERSION_RE = re.compile(
    r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+]([0-9A-Za-z.-]+)|([A-Za-z][0-9A-Za-z.-]*))?$")
_CHECKSUM_RE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(\S.*?)\s*$")
_CHECKSUM_PAREN_RE = re.compile(r"^SHA256\s*\((.+)\)\s*=\s*([0-9a-fA-F]{64})\s*$")


class UpdateError(RuntimeError):
    """A stable code for the API/UI, never a stack trace."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code
        self.detail = detail or code


def version_tuple(text: Any) -> tuple[int, int, int, int] | None:
    """A comparable version; a pre-release sorts before its final release."""
    match = _VERSION_RE.match(str(text or "").strip())
    if not match:
        return None
    major, minor, patch, suffix, pep440 = match.groups()
    return int(major), int(minor), int(patch), 0 if (suffix or pep440) else 1


def is_newer(latest: Any, current: Any) -> bool:
    left, right = version_tuple(latest), version_tuple(current)
    if left is None or right is None:
        return False
    return left > right


def _loopback(host: str) -> bool:
    return host in ("127.0.0.1", "::1", "localhost")


def safe_public_url(url: Any) -> str:
    """HTTPS anywhere, or plain HTTP only on this computer (for tests)."""
    import urllib.parse
    text = str(url or "").strip()
    try:
        parsed = urllib.parse.urlsplit(text)
    except ValueError as exc:
        raise UpdateError("bad_url", "invalid update URL") from exc
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise UpdateError("bad_url", "the update URL must be HTTP(S)")
    if parsed.scheme == "http" and not _loopback(parsed.hostname.lower()):
        raise UpdateError("bad_url",
                          "plain HTTP is only accepted on this computer")
    if parsed.username or parsed.password:
        raise UpdateError("bad_url", "the update URL cannot carry credentials")
    return text


def _basename(name: Any) -> str:
    text = str(name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not text or text in (".", "..") or len(text) > 200:
        raise UpdateError("bad_asset", "invalid release asset name")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise UpdateError("bad_asset", "invalid release asset name")
    return text


def parse_checksums(text: str) -> dict[str, str]:
    """Map ``basename -> lowercase sha256`` from a SHA256SUMS file."""
    found: dict[str, str] = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = _CHECKSUM_PAREN_RE.match(line)
        if match:
            name, digest = match.group(1), match.group(2)
        else:
            match = _CHECKSUM_RE.match(line)
            if not match:
                continue
            digest, name = match.group(1), match.group(2)
        try:
            found[_basename(name)] = digest.lower()
        except UpdateError:
            continue
    return found


def _asset_kind(name: str) -> str:
    lower = name.casefold()
    if lower.endswith(".dmg"):
        return "macos"
    if lower.endswith(".exe") or lower.endswith(".msi"):
        return "windows"
    if lower.endswith(".appimage") or lower.endswith(".deb"):
        return "linux"
    if lower.endswith(".zip") or lower.endswith((".tar.gz", ".tgz")):
        return "archive"
    if "sha256" in lower or lower.endswith(("checksums.txt", "sha256sums")):
        return "checksums"
    return "other"


class UpdateService:
    """One process-wide update checker; the scheduler is a daemon thread."""

    def __init__(self, state: Any) -> None:
        self.state = state
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._checking = False
        self._release: dict[str, Any] | None = None
        self._assets: dict[str, dict[str, Any]] = {}
        self.last_check_at: float | None = None
        self.last_error = ""
        self._receipts: list[dict[str, Any]] = []

    # -- configuration -------------------------------------------------------
    def _cfg(self) -> dict[str, Any]:
        return dict((self.state.config.all().get("updates") or {}))

    def enabled(self) -> bool:
        return bool(self._cfg().get("enabled"))

    def api_url(self) -> str:
        return safe_public_url(self._cfg().get("api_url") or DEFAULT_API_URL)

    def interval_s(self) -> float:
        try:
            hours = float(self._cfg().get("check_interval_h") or 24)
        except (TypeError, ValueError):
            hours = 24.0
        return max(1.0, min(hours, 168.0)) * 3600.0

    def downloads_dir(self) -> Path:
        root = Path(getattr(self.state.dirs, "root", ".")) / "downloads"
        root.mkdir(parents=True, exist_ok=True)
        return root

    # -- lifecycle -----------------------------------------------------------
    def start(self) -> None:
        """Start the 24 h loop; with the setting off it only waits."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._run,
                                            name="swarmbly-updates",
                                            daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                if self.enabled() and self._due():
                    self.check_now()
            except Exception as exc:  # a background check never kills the app
                log.info("update loop error: %s", type(exc).__name__)
            self._wake.wait(timeout=60.0)
            self._wake.clear()

    def _due(self) -> bool:
        if self.last_check_at is None:
            return True
        return time.time() - self.last_check_at >= self.interval_s()

    # -- egress + receipts ---------------------------------------------------
    def _remember(self, events: list[dict[str, Any]], outcome: str) -> None:
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "destinations": [], "outcome": outcome}
        hosts: list[str] = []
        for event in events:
            host = str(event.get("destino") or "")
            if host and host not in hosts:
                hosts.append(host)
        entry["destinations"] = [{"host": host,
                                  "class": egress.THIRD_PARTY,
                                  "kind": egress.UPDATE,
                                  "bytes": int(sum(
                                      int(e.get("bytes") or 0)
                                      for e in events
                                      if str(e.get("destino")) == host))}
                                 for host in hosts]
        with self._lock:
            self._receipts.append(entry)
            del self._receipts[:-_RECEIPT_LIMIT]
        log.info("update egress: outcome=%s destinations=%s", outcome,
                 ", ".join(f"{h} ({egress.THIRD_PARTY}, {egress.UPDATE})"
                           for h in hosts) or "none")

    @contextlib.contextmanager
    def _egress(self, url: str, reason: str, *,
                kind: str = egress.UPDATE,
                nbytes: int = 0) -> Iterator[egress.Ledger]:
        """Run one request inside a ledger with the third-party policy."""
        with egress.request_ledger("updates") as ledger:
            with egress.purpose(kind):
                try:
                    egress.check_call(url, nbytes, reason, kind=kind,
                                      destination_class=egress.THIRD_PARTY)
                except egress.EgressDenied as exc:
                    raise UpdateError("egress_denied", str(exc)) from exc
                log.info("update egress: GET host=%s class=%s kind=%s",
                         egress.host_of(url), egress.THIRD_PARTY, kind)
                yield ledger

    # -- network (patchable in tests) ---------------------------------------
    def _http_text(self, url: str, limit: int) -> str:
        request = urllib.request.Request(
            url, headers={"User-Agent": "SwarmblyApp",
                          "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read(limit + 1)
        if len(data) > limit:
            raise UpdateError("too_large", "the release response is too large")
        return data.decode("utf-8", "replace")

    def _http_chunks(self, url: str, limit: int) -> Iterator[bytes]:
        request = urllib.request.Request(
            url, headers={"User-Agent": "SwarmblyApp",
                          "Accept": "application/octet-stream"})
        total = 0
        with urllib.request.urlopen(request, timeout=30) as response:
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise UpdateError("too_large",
                                      "the update asset is too large")
                yield chunk

    # -- check ---------------------------------------------------------------
    def check_now(self) -> dict[str, Any]:
        """Ask the public releases API once; returns the sanitised status."""
        if not self.enabled():
            raise UpdateError("disabled",
                              "enable update checks in Settings first")
        with self._lock:
            if self._checking:
                return self.status()
            self._checking = True
        url = self.api_url()
        try:
            with self._egress(url, "comprobación de actualizaciones") as ledger:
                raw = self._http_text(url, MAX_RELEASE_BYTES)
            try:
                payload = json.loads(raw)
            except ValueError as exc:
                raise UpdateError("bad_release",
                                  "the releases API did not return JSON") from exc
            if not isinstance(payload, dict):
                raise UpdateError("bad_release", "invalid release object")
            release = self._parse_release(payload)
            with self._lock:
                self._release = release
                self._assets = {asset["name"]: asset
                                for asset in release["assets"]}
                self.last_check_at = time.time()
                self.last_error = ""
            self._remember(list(ledger.events), "ok")
            self.state.bus.publish(
                "updates.checked", available=self.banner(),
                version=(release or {}).get("version", ""))
            return self.status()
        except UpdateError as exc:
            with self._lock:
                self.last_check_at = time.time()
                self.last_error = exc.code
            self._remember([], exc.code)
            self.state.bus.publish("updates.check_failed", code=exc.code)
            return self.status()
        except Exception as exc:
            with self._lock:
                self.last_check_at = time.time()
                self.last_error = "network_error"
            self._remember([], "network_error")
            self.state.bus.publish("updates.check_failed",
                                   code="network_error")
            log.info("update check failed: %s", type(exc).__name__)
            return self.status()
        finally:
            with self._lock:
                self._checking = False

    def _parse_release(self, payload: dict[str, Any]) -> dict[str, Any]:
        tag = str(payload.get("tag_name") or payload.get("name") or "").strip()
        version = tag[1:] if tag.lower().startswith("v") else tag
        if not version or len(version) > 64:
            raise UpdateError("bad_release", "the release has no version")
        notes = str(payload.get("html_url") or "").strip()
        if not notes.startswith("https://github.com/"):
            notes = DEFAULT_NOTES_URL.format(tag=tag)
        assets: list[dict[str, Any]] = []
        for item in payload.get("assets") or []:
            if not isinstance(item, dict):
                continue
            try:
                name = _basename(item.get("name"))
                asset_url = safe_public_url(item.get("browser_download_url"))
            except UpdateError:
                continue
            assets.append({"name": name,
                           "size": int(item.get("size") or 0),
                           "kind": _asset_kind(name),
                           "url": asset_url})
        return {"version": version, "tag": tag,
                "name": str(payload.get("name") or version)[:200],
                "notes_url": notes,
                "published_at": str(payload.get("published_at") or ""),
                "assets": assets}

    # -- status / banner -----------------------------------------------------
    def banner(self) -> bool:
        with self._lock:
            release = self._release
            dismissed = str(self._cfg().get("dismissed_version") or "")
        if not release or not self.enabled():
            return False
        if not is_newer(release.get("version"), _current_version()):
            return False
        return str(release.get("version") or "") != dismissed

    def dismiss(self, version: str = "") -> dict[str, Any]:
        with self._lock:
            release = self._release or {}
            target = str(version or release.get("version") or "").strip()
        if target:
            self.state.config.update({"updates": {"dismissed_version": target}})
        return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            release = dict(self._release) if self._release else None
            assets = [{"name": a["name"], "size": a["size"],
                       "kind": a["kind"]}
                      for a in self._assets.values()]
            receipts = [dict(item) for item in self._receipts]
            checking = self._checking
            last_error = self.last_error
            last_check = self.last_check_at
        if release is not None:
            release["assets"] = assets
            release["is_newer"] = is_newer(release.get("version"),
                                           _current_version())
        return {"enabled": self.enabled(),
                "current_version": _current_version(),
                "check_interval_h": round(self.interval_s() / 3600.0, 2),
                "checking": checking,
                "last_check_at": last_check,
                "last_error": last_error,
                "latest": release,
                "banner": self.banner(),
                "dismissed_version": str(
                    self._cfg().get("dismissed_version") or ""),
                "receipts": receipts}

    # -- download (verify, never install) -----------------------------------
    def _checksum_text(self) -> str:
        checksum = next((asset for asset in self._assets.values()
                         if asset["kind"] == "checksums"), None)
        if checksum is None:
            raise UpdateError("checksum_missing",
                              "the release has no SHA256SUMS asset")
        with self._egress(
                checksum["url"],
                "descarga de SHA256SUMS de la actualización",
                nbytes=int(checksum.get("size") or 0)) as ledger:
            text = self._http_text(checksum["url"], MAX_CHECKSUM_BYTES)
        self._remember(list(ledger.events), "checksums")
        return text

    def download(self, asset_name: str = "") -> dict[str, Any]:
        """Download one release asset, verify its SHA-256, never install it."""
        if not self.enabled():
            raise UpdateError("disabled",
                              "enable update checks in Settings first")
        with self._lock:
            release = self._release
            assets = dict(self._assets)
        if release is None:
            raise UpdateError("no_release", "check for a release first")
        name = _basename(asset_name) if asset_name else ""
        if not name:
            name = self._default_asset(assets)
        asset = assets.get(name)
        if asset is None:
            raise UpdateError("unknown_asset", "that asset is not in the release")
        if asset["kind"] == "checksums":
            raise UpdateError("bad_asset", "that is the checksum file")
        expected = parse_checksums(self._checksum_text()).get(name)
        if not expected:
            raise UpdateError("checksum_missing",
                              f"the release's SHA256SUMS does not name {name}")
        target = self.downloads_dir() / name
        partial = target.with_name(f".{name}.part")
        digest = hashlib.sha256()
        total = 0
        with self._egress(
                asset["url"],
                "descarga de una actualización (sin instalar)",
                nbytes=int(asset.get("size") or 0)) as ledger:
            try:
                with open(partial, "wb") as handle:
                    for chunk in self._http_chunks(asset["url"],
                                                   MAX_DOWNLOAD_BYTES):
                        digest.update(chunk)
                        total += len(chunk)
                        handle.write(chunk)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                try:
                    partial.unlink()
                except OSError:
                    pass
                raise
        actual = digest.hexdigest()
        if actual != expected:
            try:
                partial.unlink()
            except OSError:
                pass
            self._remember(list(ledger.events), "checksum_mismatch")
            raise UpdateError("checksum_mismatch",
                              "the downloaded file does not match SHA256SUMS")
        os.chmod(partial, 0o600)
        os.replace(partial, target)
        self._remember(list(ledger.events), "downloaded")
        return {"ok": True, "name": name, "path": str(target),
                "sha256": actual, "expected": expected, "bytes": total,
                "installed": False,
                "note": "the file was only saved; nothing was installed"}

    @staticmethod
    def _default_asset(assets: dict[str, dict[str, Any]]) -> str:
        import platform
        system = platform.system().lower()
        wanted = {"darwin": "macos", "windows": "windows"}.get(system, "linux")
        for asset in assets.values():
            if asset["kind"] == wanted:
                return asset["name"]
        for asset in assets.values():
            if asset["kind"] in ("archive", "other"):
                return asset["name"]
        raise UpdateError("unknown_asset",
                          "the release has no file for this system")



def _current_version() -> str:
    import swarmbly_app
    return str(swarmbly_app.__version__)
