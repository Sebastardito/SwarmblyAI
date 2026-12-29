# SPDX-License-Identifier: AGPL-3.0-only
"""Pairing rendezvous: a short-lived, in-memory mailbox for two strangers.

Protocol version 3.  Two people who are not yet in a circle together meet
here with a short one-time code.  The relay never sees the code: both Apps
derive a *slot* from it with scrypt and present only that.  The first App
(the host) opens the slot and waits; the second (the guest) joins it; the
relay then forwards a handful of small JSON messages between them until one
side closes or the slot expires.

What the relay keeps: nothing on disk, and in memory only the slot hash, the
two connections and counters.  The messages themselves are authenticated
end to end by the Apps with a key derived from the code (the relay cannot
forge or alter them); they carry a signed join request and, if the host's
person accepts, the host's signed circle manifest.  No prompt, answer or
document ever travels here.

Frames (all after the outer TLS):

* ``{"type": "rendezvous", "v": 3, "slot": <64 hex>, "role": "host"}``
  → ``{"type": "rendezvous_open", "expires_in": s}``
* ``{"type": "rendezvous", "v": 3, "slot": <64 hex>, "role": "guest"}``
  → ``{"type": "rendezvous_joined"}`` to the guest and
  ``{"type": "rendezvous_guest"}`` to the host
* ``{"type": "rendezvous_msg", "body": {...}}`` either way, forwarded as is
* ``{"type": "close"}`` either way → the other side gets
  ``{"type": "rendezvous_closed"}``

A guest whose slot does not exist (a wrong or used code) counts as a failed
code attempt for its source address, with the same limiter as operator
enrolment codes.
"""

from __future__ import annotations

import asyncio
import contextlib
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable, Deque

from .protocol import (FrameError, RelayError, error_frame, frame_size,
                       read_frame, write_frame)

RENDEZVOUS_VERSION = 3
SLOT_RE = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_TTL = 900.0
MAX_MESSAGE_BYTES = 16 * 1024
MAX_MESSAGES_PER_SIDE = 8


@dataclass(eq=False)
class Slot:
    slot: str
    host_writer: asyncio.StreamWriter
    source: str
    deadline: float
    guest_writer: asyncio.StreamWriter | None = None
    guest_joined: asyncio.Event = field(default_factory=asyncio.Event)
    closed: bool = False
    used: bool = False


class RendezvousHub:
    """The relay's pairing slots.  One instance per running relay."""

    def __init__(self, *, ttl: float = DEFAULT_TTL, max_slots: int = 256,
                 max_slots_per_source: int = 4, opens_per_hour: int = 30,
                 code_limits: Any = None, log: Any = None,
                 clock: Callable[[], float] | None = None) -> None:
        self.ttl = max(30.0, float(ttl))
        self.max_slots = max(1, int(max_slots))
        self.max_slots_per_source = max(1, int(max_slots_per_source))
        self.opens_per_hour = max(1, int(opens_per_hour))
        self.code_limits = code_limits
        self.log = log
        self._clock = clock or time.monotonic
        self._slots: dict[str, Slot] = {}
        self._opens: dict[str, Deque[float]] = defaultdict(deque)

    # -- bookkeeping ---------------------------------------------------------
    def active(self) -> int:
        return sum(1 for slot in self._slots.values() if not slot.closed)

    def _per_source(self, source: str) -> int:
        return sum(1 for slot in self._slots.values()
                   if slot.source == source and not slot.closed)

    def _allow_open(self, source: str) -> bool:
        now = self._clock()
        opens = self._opens[source]
        while opens and opens[0] <= now - 3600.0:
            opens.popleft()
        if len(opens) >= self.opens_per_hour:
            return False
        opens.append(now)
        return True

    def _remaining(self, slot: Slot) -> float:
        return slot.deadline - self._clock()

    # -- entry point -----------------------------------------------------------
    async def serve(self, reader: asyncio.StreamReader,
                    writer: asyncio.StreamWriter, source: str,
                    frame: dict[str, Any]) -> None:
        """Handle a connection whose first frame is ``rendezvous``."""
        slot_id = str(frame.get("slot") or "").lower()
        role = str(frame.get("role") or "")
        if not SLOT_RE.fullmatch(slot_id):
            raise RelayError("invalid_slot", "slot must be 64 lowercase hex")
        if role == "host":
            await self._serve_host(reader, writer, source, slot_id)
        elif role == "guest":
            await self._serve_guest(reader, writer, source, slot_id)
        else:
            raise RelayError("invalid_role", "role must be host or guest")

    async def _serve_host(self, reader: asyncio.StreamReader,
                          writer: asyncio.StreamWriter, source: str,
                          slot_id: str) -> None:
        if slot_id in self._slots:
            raise RelayError("slot_taken", "choose a new code")
        if self.active() >= self.max_slots:
            raise RelayError("relay_busy", "too many open pairing codes")
        if self._per_source(source) >= self.max_slots_per_source:
            raise RelayError("limit_slots",
                             "too many open pairing codes from this address")
        if not self._allow_open(source):
            raise RelayError("rate_limited",
                             "too many pairing codes this hour from this address")
        slot = Slot(slot=slot_id, host_writer=writer, source=source,
                    deadline=self._clock() + self.ttl)
        self._slots[slot_id] = slot
        self._log("rendezvous open source=%s", source)
        try:
            await write_frame(writer, {"type": "rendezvous_open",
                                       "v": RENDEZVOUS_VERSION,
                                       "expires_in": int(self.ttl)})
            await self._pump(reader, slot, side="host")
        finally:
            await self._close(slot, from_side="host")

    async def _serve_guest(self, reader: asyncio.StreamReader,
                           writer: asyncio.StreamWriter, source: str,
                           slot_id: str) -> None:
        limits = self.code_limits
        if limits is not None and limits.blocked(source):
            raise RelayError("code_rate_limited",
                             "too many wrong codes from this address")
        slot = self._slots.get(slot_id)
        if (slot is None or slot.closed or slot.used
                or self._remaining(slot) <= 0):
            if limits is not None:
                limits.failure(source)
            self._log("rendezvous refused source=%s code=no_such_code", source)
            raise RelayError("no_such_code",
                             "the code is wrong, used or expired")
        slot.used = True
        slot.guest_writer = writer
        if limits is not None:
            limits.success(source)
        try:
            await write_frame(writer, {"type": "rendezvous_joined",
                                       "v": RENDEZVOUS_VERSION,
                                       "expires_in": int(max(0, self._remaining(slot)))})
            await write_frame(slot.host_writer, {"type": "rendezvous_guest",
                                                 "v": RENDEZVOUS_VERSION})
            slot.guest_joined.set()
            self._log("rendezvous joined source=%s", source)
            await self._pump(reader, slot, side="guest")
        finally:
            await self._close(slot, from_side="guest")

    async def _pump(self, reader: asyncio.StreamReader, slot: Slot,
                    *, side: str) -> None:
        sent = 0
        while not slot.closed:
            remaining = self._remaining(slot)
            if remaining <= 0:
                raise RelayError("expired", "the pairing code expired")
            try:
                frame = await read_frame(reader, max_bytes=MAX_MESSAGE_BYTES + 1024,
                                         timeout=remaining)
            except asyncio.TimeoutError:
                raise RelayError("expired", "the pairing code expired") from None
            except (asyncio.IncompleteReadError, ConnectionError):
                return
            kind = frame.get("type")
            if kind == "close":
                return
            if kind == "ping":
                await write_frame(self._writer(slot, side), {"type": "pong"})
                continue
            if kind != "rendezvous_msg":
                raise RelayError("unknown_message", str(kind))
            body = frame.get("body")
            if not isinstance(body, dict) or frame_size(body) > MAX_MESSAGE_BYTES:
                raise RelayError("bad_message",
                                 f"body must be an object of at most "
                                 f"{MAX_MESSAGE_BYTES} bytes")
            sent += 1
            if sent > MAX_MESSAGES_PER_SIDE:
                raise RelayError("too_many_messages")
            other = slot.guest_writer if side == "host" else slot.host_writer
            if other is None:
                raise RelayError("no_guest", "nobody has used this code yet")
            await write_frame(other, {"type": "rendezvous_msg", "body": body})

    @staticmethod
    def _writer(slot: Slot, side: str) -> asyncio.StreamWriter:
        writer = slot.host_writer if side == "host" else slot.guest_writer
        assert writer is not None
        return writer

    async def _close(self, slot: Slot, *, from_side: str) -> None:
        if slot.closed:
            return
        slot.closed = True
        if self._slots.get(slot.slot) is slot:
            self._slots.pop(slot.slot, None)
        other = slot.guest_writer if from_side == "host" else slot.host_writer
        if other is not None:
            with contextlib.suppress(Exception):
                await write_frame(other, {"type": "rendezvous_closed"})
            with contextlib.suppress(Exception):
                other.close()

    def _log(self, message: str, *args: Any) -> None:
        if self.log is not None:
            self.log.info(message, *args)


__all__ = ["RendezvousHub", "RENDEZVOUS_VERSION", "SLOT_RE",
           "MAX_MESSAGE_BYTES", "MAX_MESSAGES_PER_SIDE", "FrameError",
           "error_frame"]
