# SPDX-License-Identifier: AGPL-3.0-only
"""Loopback health/status endpoint for the relay.

The relay's public port speaks the binary relay protocol, so a plain HTTP
probe cannot share it.  A small HTTP server on ``127.0.0.1`` (never published
by the deployment kit) answers:

* ``GET /healthz``  — liveness only: ``{"status": "ok", "uptime_s": N}``
* ``GET /status``   — metadata only: uptime, circles served, members
  connected, splices active and short circle prefixes.  It never returns node
  ids, member lists, signatures or payloads.

There is no write route and no authentication token to leak: the endpoint is
bound to loopback and the process has no other admin surface.
"""

from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

log = logging.getLogger("swarmbly.relay.health")


class _Handler(BaseHTTPRequestHandler):
    server_version = "swarmbly-relay-health"
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        log.debug("status request %s", fmt % args)

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False,
                          sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        provider: Callable[[], dict[str, Any]] = self.server.status_provider  # type: ignore[attr-defined]
        try:
            if path in ("/healthz", "/health"):
                snapshot = provider()
                self._send(200, {"status": "ok",
                                 "uptime_s": snapshot.get("uptime_s", 0)})
                return
            if path in ("/status", "/readyz"):
                self._send(200, provider())
                return
            self._send(404, {"status": "error", "code": "not_found"})
        except Exception:  # never take the relay down for a status request
            log.exception("status endpoint failed")
            self._send(500, {"status": "error", "code": "internal"})

    def do_HEAD(self) -> None:  # noqa: N802 - http.server API
        self.do_GET()


class HealthServer:
    """A daemon-thread HTTP server with a status provider callback."""

    def __init__(self, host: str, port: int,
                 provider: Callable[[], dict[str, Any]]) -> None:
        self.host = host
        self.port = int(port)
        self._provider = provider
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.port == 0:
            return
        self._httpd = ThreadingHTTPServer((self.host, self.port), _Handler)
        self._httpd.daemon_threads = True
        self._httpd.status_provider = self._provider  # type: ignore[attr-defined]
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="swarmbly-relay-health",
            daemon=True)
        self._thread.start()
        log.info("health endpoint listening host=%s port=%d", self.host, self.port)

    def stop(self) -> None:
        httpd = self._httpd
        self._httpd = None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    @property
    def address(self) -> tuple[str, int]:
        return self.host, self.port
