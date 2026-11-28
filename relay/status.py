# SPDX-License-Identifier: AGPL-3.0-only
"""Read the relay's loopback health/status endpoint from the command line.

    python -m relay.status                 # human summary, 127.0.0.1:8766
    python -m relay.status --json          # the same metadata as JSON
    python -m relay.status --port 9900

The endpoint is metadata-only and deliberately separate from the public relay
port; the relay process must be started with ``--status-port`` (the deployment
kit does that).  The command never needs the relay's TLS certificate.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any


def fetch(host: str = "127.0.0.1", port: int = 8766,
          timeout: float = 3.0) -> dict[str, Any]:
    url = f"http://{host}:{int(port)}/status"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _duration(seconds: float) -> str:
    total = max(0, int(float(seconds or 0)))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def _human(payload: dict[str, Any]) -> str:
    lines = [
        f"relay {payload.get('status', '?')} · up {_duration(payload.get('uptime_s', 0))}",
        f"circles served:   {int(payload.get('circles_served') or 0)}",
        f"members connected:{int(payload.get('members_connected') or 0):>4}",
        f"splices active:   {int(payload.get('splices_active') or 0)}",
    ]
    circles = payload.get("circles") or []
    if circles:
        lines.append("circles (short prefix / version / members):")
        for circle in circles:
            lines.append(
                f"  {circle.get('circle', '?')}  v{circle.get('version', 0)}  "
                f"{circle.get('members', 0)} member(s)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m relay.status",
        description="Read the relay's loopback metadata endpoint")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        payload = fetch(args.host, args.port, args.timeout)
    except (OSError, urllib.error.URLError, ValueError) as exc:
        print(f"error: cannot read {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(_human(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
