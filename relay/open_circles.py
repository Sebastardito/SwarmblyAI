# SPDX-License-Identifier: AGPL-3.0-only
"""Small circles that registered without an operator code (protocol v3).

An operator may let small circles start on their relay without issuing a
code: ``--open-circles N`` accepts the first signed manifest of an unknown
circle when it lists at most N members, and later pushes stay capped at N.
Off by default (N = 0): the relay then behaves exactly as before.

The cap must survive a restart, so each such circle is remembered in a tiny
JSON file next to the operator state: circle id, cap and the UTC time.  No
node ids, addresses or names are written.  Abuse limits live in memory: a
source address may start a few circles per day and the relay serves a
bounded number of open circles in total.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Callable, Deque

FILENAME = "open-circles.json"


class OpenCircles:
    def __init__(self, path: Path | None, *, max_members: int = 0,
                 per_source_per_day: int = 3, max_total: int = 200,
                 clock: Callable[[], float] | None = None) -> None:
        self.path = path
        self.max_members = max(0, int(max_members))
        self.per_source_per_day = max(1, int(per_source_per_day))
        self.max_total = max(1, int(max_total))
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._starts: dict[str, Deque[float]] = defaultdict(deque)
        self._circles: dict[str, dict] = self._read()

    @property
    def enabled(self) -> bool:
        return self.max_members > 0 and self.path is not None

    def _read(self) -> dict[str, dict]:
        if self.path is None or not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # Fail closed for the cap: an unreadable file means pushes to
            # circles we cannot identify are treated as operator circles,
            # which the operator controls anyway.
            return {}
        circles = data.get("circles") if isinstance(data, dict) else None
        return {str(k): dict(v) for k, v in (circles or {}).items()
                if isinstance(v, dict)}

    def _write(self) -> None:
        assert self.path is not None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"version": 1, "circles": self._circles},
                             indent=2, sort_keys=True)
        fd, tmp = tempfile.mkstemp(prefix=".open-", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp, self.path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def cap_for(self, circle_id: str) -> int | None:
        with self._lock:
            entry = self._circles.get(circle_id)
        if entry is None:
            return None
        try:
            return int(entry.get("max_members"))
        except (TypeError, ValueError):
            return self.max_members or 1

    def may_start(self, source: str) -> tuple[bool, str]:
        """Can ``source`` start one more open circle now?  Does not record."""
        if not self.enabled:
            return False, "open circles are not enabled on this relay"
        with self._lock:
            if len(self._circles) >= self.max_total:
                return False, "this relay serves its maximum of open circles"
            starts = self._prune(source)
            if len(starts) >= self.per_source_per_day:
                return False, "too many new circles from this address today"
        return True, ""

    def _prune(self, source: str) -> Deque[float]:
        now = self._clock()
        starts = self._starts[source]
        while starts and starts[0] <= now - 86400.0:
            starts.popleft()
        return starts

    def record(self, circle_id: str, source: str) -> None:
        with self._lock:
            self._prune(source).append(self._clock())
            self._circles[circle_id] = {
                "max_members": self.max_members,
                "created_at": dt.datetime.now(dt.timezone.utc)
                .replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            }
            self._write()

    def count(self) -> int:
        with self._lock:
            return len(self._circles)


def default_path(state_path: Path | None) -> Path | None:
    return None if state_path is None else state_path.parent / FILENAME
