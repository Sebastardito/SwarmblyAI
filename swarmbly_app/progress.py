"""Live steps of one request, for the activity rail.

A request can spend a long time where nothing is visible: a model loading
into memory, a slow public source, a page that takes seconds to arrive.  Each
of those places reports a short step here; the chat turns them into
``request.step`` events so the rail shows that work goes on (7 Dec 2026:
"que no parezca que el sistema se congeló").

The sink is a context variable: code deep in a search or a model call reports
without knowing the request.  Work handed to a thread must run in a copy of
the context (:func:`submit`), or its steps are lost.
"""
from __future__ import annotations

import contextvars
import itertools
import time
from concurrent.futures import Executor, Future
from typing import Any, Callable

Sink = Callable[[dict[str, Any]], None]

_SINK: contextvars.ContextVar[Sink | None] = contextvars.ContextVar("swarmbly_progress", default=None)
_ids = itertools.count(1)


def set_sink(sink: Sink | None) -> contextvars.Token:
    return _SINK.set(sink)


def reset_sink(token: contextvars.Token) -> None:
    _SINK.reset(token)


def active() -> bool:
    return _SINK.get() is not None


def _emit(event: dict[str, Any]) -> None:
    sink = _SINK.get()
    if sink is None:
        return
    try:
        sink(event)
    except Exception:
        pass                    # the rail must never break the request


class Step:
    """One step: started now, ended by :meth:`done` or :meth:`fail`."""

    def __init__(self, key: str, **detail: Any):
        self.id = f"s{next(_ids)}"
        self.key = key
        self.started = time.monotonic()
        self.ended = False
        _emit({"id": self.id, "key": key, "status": "running", **_clean(detail)})

    def update(self, **detail: Any) -> None:
        if not self.ended:
            _emit({"id": self.id, "key": self.key, "status": "running", **_clean(detail)})

    def _end(self, status: str, detail: dict[str, Any]) -> None:
        if self.ended:
            return
        self.ended = True
        _emit({"id": self.id, "key": self.key, "status": status,
               "elapsed_ms": int((time.monotonic() - self.started) * 1000), **_clean(detail)})

    def done(self, **detail: Any) -> None:
        self._end("completed", detail)

    def skip(self, **detail: Any) -> None:
        self._end("skipped", detail)

    def fail(self, **detail: Any) -> None:
        self._end("failed", detail)

    def __enter__(self) -> "Step":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is not None:
            self.fail(error=type(exc).__name__)
        else:
            self.done()


def step(key: str, **detail: Any) -> Step:
    return Step(key, **detail)


def note(key: str, **detail: Any) -> None:
    """A finished fact with no duration ("12 passages found")."""
    _emit({"id": f"s{next(_ids)}", "key": key, "status": "completed", **_clean(detail)})


def submit(pool: Executor, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Future:
    """``pool.submit`` in a copy of this context (progress sink, egress ledger)."""
    ctx = contextvars.copy_context()
    return pool.submit(ctx.run, fn, *args, **kwargs)


def _clean(detail: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in detail.items():
        if v is None:
            continue
        if isinstance(v, str):
            v = v[:200]
        elif isinstance(v, (list, tuple)):
            v = [str(x)[:120] for x in list(v)[:8]]
        elif not isinstance(v, (int, float, bool)):
            v = str(v)[:200]
        out[k] = v
    return out
