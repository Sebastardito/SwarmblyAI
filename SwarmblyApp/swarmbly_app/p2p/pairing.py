"""«Connect with someone»: pairing two Apps with a short one-time code (0.10).

Two people who are not in a circle together meet at the relay with an
8-character code such as ``7KQ4-M2XD``. The person who asked for the code
(the *host*) sees who wants to connect, with a 6-digit safety number that is
the same on both screens, and presses Accept. Behind the scenes the host
adds the guest to its own small circle («My connections»), signs the new
manifest, pushes it to the relay, and hands it to the guest; from then on
the relay splices the two like any circle members.

How the code is protected:

* The relay never sees the code. Both Apps derive 64 bytes from it with
  scrypt (N=2^14): the first 32 name the relay *slot*, the last 32 are an
  HMAC key. A relay operator who wanted the code back would have to run
  scrypt for each of the 2^40 possible codes.
* Every message between the two Apps carries an HMAC-SHA256 with that key,
  so the relay (or anyone else) cannot forge or change one without the code.
* The guest's request is also signed with its node key and names the slot,
  so it cannot be replayed to another pairing; the host's manifest is signed
  with the host's key as always.
* The code works once, for 15 minutes, and the relay limits wrong guesses
  per address. The human Accept is the final gate.

What travels: the guest's name, public key and addresses; the host's name,
public key and the signed circle manifest. Never a prompt, an answer or a
document.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import re
import secrets
import ssl
import threading
import time
import uuid
from typing import Any, Callable

from ..identity import b64url, b64url_decode
from .messages import canonical_bytes, verify_signed
from .relay_client import certificate_fingerprint, encode_frame, read_frame

# Crockford base32: no I, L, O or U, so a code read aloud is not ambiguous.
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH = 8
PAIR_LINK_PREFIX = "swarmbly-pair:"
PAIR_PURPOSE = "swarmbly-pair-v1"
SCRYPT_SALT = b"swarmbly-pair-v1"
DEFAULT_TTL_S = 900
GUEST_WAIT_S = 900
MAX_PEER_NAME = 64

E_PAIR_CODE = "E_PAIR_CODE"
E_PAIR_RELAY = "E_PAIR_RELAY"
E_PAIR_BUSY = "E_PAIR_BUSY"
E_PAIR_STATE = "E_PAIR_STATE"
E_PAIR_PROTOCOL = "E_PAIR_PROTOCOL"


class PairingError(RuntimeError):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------------------
# Codes, keys, labels
# ---------------------------------------------------------------------------

def new_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    return f"{raw[:4]}-{raw[4:]}"


_CONFUSABLE = str.maketrans({"O": "0", "I": "1", "L": "1", "U": "V"})


def normalise_code(text: Any) -> str:
    """``7kq4 m2xd`` → ``7KQ4-M2XD``; raises on anything else."""
    cleaned = re.sub(r"[\s\-_.]", "", str(text or "")).upper().translate(_CONFUSABLE)
    if len(cleaned) != CODE_LENGTH or any(ch not in CODE_ALPHABET for ch in cleaned):
        raise PairingError(E_PAIR_CODE,
                           "a pairing code has 8 letters and digits, like 7KQ4-M2XD")
    return f"{cleaned[:4]}-{cleaned[4:]}"


def derive(code: str) -> tuple[str, bytes]:
    """(slot hex for the relay, HMAC key kept by the two Apps)."""
    material = hashlib.scrypt(normalise_code(code).encode("ascii"),
                              salt=SCRYPT_SALT, n=2 ** 14, r=8, p=1,
                              maxmem=64 * 1024 * 1024, dklen=64)
    return material[:32].hex(), material[32:]


def seal(key: bytes, body: dict[str, Any]) -> dict[str, Any]:
    unsigned = {k: v for k, v in body.items() if k != "mac"}
    tag = hmac.new(key, canonical_bytes(unsigned), hashlib.sha256).digest()
    return {**unsigned, "mac": b64url(tag)}


def unseal(key: bytes, body: Any) -> dict[str, Any]:
    if not isinstance(body, dict) or not isinstance(body.get("mac"), str):
        raise PairingError(E_PAIR_PROTOCOL, "message without authentication")
    unsigned = {k: v for k, v in body.items() if k != "mac"}
    expected = hmac.new(key, canonical_bytes(unsigned), hashlib.sha256).digest()
    try:
        given = b64url_decode(body["mac"])
    except Exception:
        given = b""
    if not hmac.compare_digest(expected, given):
        raise PairingError(E_PAIR_PROTOCOL,
                           "a message failed authentication (wrong code?)")
    return unsigned


def fingerprint(node_id: str) -> str:
    """Four characters from the node key, shown after a name: «Seb · K7PX»."""
    try:
        raw = b64url_decode(node_id)
    except Exception:
        raw = str(node_id).encode("utf-8")
    digest = hashlib.sha256(b"swarmbly-name-v1|" + raw).digest()
    value = int.from_bytes(digest[:3], "big")
    out = []
    for _ in range(4):
        out.append(CODE_ALPHABET[value & 31])
        value >>= 5
    return "".join(out)


def label(name: str, node_id: str) -> str:
    name = str(name or "").strip() or "Swarmbly"
    return f"{name} · {fingerprint(node_id)}"


def safety_number(key: bytes, first: str, second: str) -> str:
    a, b = sorted([str(first), str(second)])
    digest = hmac.new(key, f"safety|{a}|{b}".encode("utf-8"),
                      hashlib.sha256).digest()
    value = int.from_bytes(digest[:4], "big") % 1_000_000
    return f"{value // 1000:03d} {value % 1000:03d}"


def relay_text(relay: dict[str, Any]) -> str:
    return (f"{relay['host']}:{int(relay['port'])}"
            f"#sha256={relay['tls_cert_sha256']}")


def pair_link(code: str, relay: dict[str, Any]) -> str:
    """One line to paste: the code plus the relay it was opened on."""
    return f"{PAIR_LINK_PREFIX}{normalise_code(code)}@{relay_text(relay)}"


def parse_pair_input(text: Any) -> tuple[str, dict[str, Any] | None]:
    """A bare code, or a ``swarmbly-pair:CODE@host:port#sha256=pin`` line."""
    from .circles import CircleError, normalise_relay, parse_relay_link

    value = str(text or "").strip()
    if not value:
        raise PairingError(E_PAIR_CODE, "type the code you were given")
    if not value.lower().startswith(PAIR_LINK_PREFIX):
        return normalise_code(value), None
    rest = value[len(PAIR_LINK_PREFIX):]
    code_part, sep, relay_part = rest.partition("@")
    if not sep:
        raise PairingError(E_PAIR_CODE, "the pairing link names no relay")
    try:
        parsed = parse_relay_link(f"relay://{relay_part}")
        relay = normalise_relay(parsed["relay"])
    except CircleError as exc:
        raise PairingError(E_PAIR_RELAY, exc.detail) from exc
    return normalise_code(code_part), relay


# ---------------------------------------------------------------------------
# The rendezvous connection (relay protocol v3)
# ---------------------------------------------------------------------------

class Rendezvous:
    """One pinned TLS connection to the relay's pairing mailbox."""

    def __init__(self, relay: dict[str, Any], *, timeout: float = 10.0) -> None:
        self.relay = relay
        self.timeout = timeout
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None
        # One reader task feeds a queue, so a short wait never cuts a frame
        # in half (a timeout inside readexactly would lose bytes).
        self._frames: asyncio.Queue | None = None
        self._pump: asyncio.Task | None = None

    async def open(self, slot: str, role: str) -> dict[str, Any]:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE   # the SHA-256 pin is checked below
        host, port = str(self.relay["host"]), int(self.relay["port"])
        try:
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=context,
                                        server_hostname=host), self.timeout)
        except (OSError, asyncio.TimeoutError) as exc:
            raise PairingError(E_PAIR_RELAY,
                               f"the relay {host}:{port} cannot be reached") from exc
        observed = certificate_fingerprint(self.writer)
        if not observed or not hmac.compare_digest(
                observed, str(self.relay["tls_cert_sha256"]).lower()):
            await self.close()
            raise PairingError(E_PAIR_RELAY,
                               "the relay certificate does not match its pin")
        self._frames = asyncio.Queue()
        self._pump = asyncio.create_task(self._read_frames())
        await self.send_frame({"type": "rendezvous", "v": 3, "slot": slot,
                               "role": role})
        try:
            return await self.recv(self.timeout)
        except asyncio.TimeoutError as exc:
            raise PairingError(E_PAIR_RELAY,
                               "the relay did not answer (is it updated to "
                               "protocol v3?)") from exc

    async def _read_frames(self) -> None:
        assert self.reader is not None and self._frames is not None
        while True:
            try:
                frame = await read_frame(self.reader)
            except Exception:
                await self._frames.put({"type": "rendezvous_closed"})
                return
            await self._frames.put(frame)

    async def send_frame(self, frame: dict[str, Any]) -> None:
        assert self.writer is not None
        self.writer.write(encode_frame(frame))
        await self.writer.drain()

    async def send(self, body: dict[str, Any]) -> None:
        await self.send_frame({"type": "rendezvous_msg", "body": body})

    async def recv(self, timeout: float) -> dict[str, Any]:
        """The next frame; raises ``asyncio.TimeoutError`` when none came."""
        assert self._frames is not None
        return await asyncio.wait_for(self._frames.get(), max(0.05, timeout))

    async def close(self) -> None:
        writer, self.writer = self.writer, None
        if self._pump is not None:
            self._pump.cancel()
            self._pump = None
        if writer is None:
            return
        try:
            writer.write(encode_frame({"type": "close"}))
            await asyncio.wait_for(writer.drain(), 1.0)
        except Exception:
            pass
        try:
            writer.close()
            await asyncio.wait_for(writer.wait_closed(), 1.0)
        except Exception:
            pass


def _relay_refusal(frame: dict[str, Any]) -> PairingError:
    code = str(frame.get("code") or "refused")
    if code in ("no_such_code", "code_rate_limited"):
        return PairingError(E_PAIR_CODE, code)
    if code in ("expected_register", "unknown_message"):
        # A relay older than protocol v3 reads the first frame as a register.
        return PairingError(E_PAIR_RELAY,
                            "relay_too_old: this relay does not support "
                            "pairing codes yet (it needs protocol v3)")
    return PairingError(E_PAIR_RELAY, code)


# ---------------------------------------------------------------------------
# The service: one pairing at a time, each in its own thread and event loop
# ---------------------------------------------------------------------------

class PairingService:
    """Host and guest flows. ``circles`` is the App's CircleService."""

    FINAL = frozenset({"connected", "declined", "expired", "cancelled",
                       "error"})

    def __init__(self, circles: Any, config: Any, bus: Any, *,
                 timeout: float | None = None,
                 ttl_s: int = DEFAULT_TTL_S,
                 push_wait_s: float = 20.0,
                 connect_after: bool = True,
                 clock: Callable[[], float] = time.time) -> None:
        self.circles = circles
        self.config = config
        self.bus = bus
        self._timeout = timeout
        self.ttl_s = int(ttl_s)
        self.push_wait_s = float(push_wait_s)
        self.connect_after = bool(connect_after)
        self._clock = clock
        self._lock = threading.RLock()
        self._session: dict[str, Any] | None = None
        self._decision: threading.Event = threading.Event()
        self._cancel: threading.Event = threading.Event()
        self._thread: threading.Thread | None = None

    # -- public API ----------------------------------------------------------
    def timeout(self) -> float:
        if self._timeout is not None:
            return self._timeout
        try:
            return float(self.config.get("circle.relay_timeout_s") or 8.0)
        except (TypeError, ValueError):
            return 8.0

    def status(self) -> dict[str, Any]:
        with self._lock:
            session = dict(self._session) if self._session else None
        relay = self.circles.default_relay()
        name = self.circles.display_name()
        return {
            "me": {"node_id": self.circles.node_id, "name": name,
                   "label": label(name, self.circles.node_id),
                   "name_set": bool(str(self.config.get("circle.node_name")
                                        or "").strip())},
            "relay": relay,
            "relay_ready": relay is not None,
            "session": _public(session),
        }

    def start_host(self) -> dict[str, Any]:
        relay = self.circles.default_relay()
        if relay is None:
            raise PairingError(E_PAIR_RELAY,
                               "no relay is configured: paste the relay "
                               "address once in «Connect with someone»")
        code = new_code()
        slot, key = derive(code)
        session = self._begin("host", relay=relay, code=code)
        session.update(link=pair_link(code, relay),
                       expires_at=int(self._clock()) + self.ttl_s)
        self._run(self._host_flow, session, slot, key)
        return self.status()

    def start_guest(self, text: Any) -> dict[str, Any]:
        code, relay = parse_pair_input(text)
        if relay is None:
            relay = self.circles.default_relay()
            if relay is None:
                raise PairingError(
                    E_PAIR_RELAY,
                    "this computer has no relay yet: ask for the whole "
                    "pairing line (swarmbly-pair:…) instead of the code")
        elif self.circles.default_relay() is None:
            self.circles.set_default_relay(relay)
        slot, key = derive(code)
        session = self._begin("guest", relay=relay, code=code)
        session.update(expires_at=int(self._clock()) + GUEST_WAIT_S)
        self._run(self._guest_flow, session, slot, key)
        return self.status()

    def answer(self, accept: bool) -> dict[str, Any]:
        with self._lock:
            session = self._session
            if (session is None or session.get("role") != "host"
                    or session.get("status") != "asking"):
                raise PairingError(E_PAIR_STATE,
                                   "there is no connection request to answer")
            session["decision"] = "accept" if accept else "decline"
        self._decision.set()
        return self.status()

    def cancel(self) -> dict[str, Any]:
        with self._lock:
            session = self._session
            if session is not None and session.get("status") not in self.FINAL:
                self._cancel.set()
                self._decision.set()
        return self.status()

    def _connect_soon(self, session: dict[str, Any], node_id: str, *,
                      delays: tuple[float, ...]) -> None:
        """0.10.0b2: open the connection right after pairing, so the
        connectivity panel shows how the other computer is reached without
        waiting for the first question."""
        if not self.connect_after:
            return
        threading.Thread(target=_connect_target,
                         args=(self, session, node_id, delays),
                         name="pair-connect", daemon=True).start()

    def wait(self, timeout: float = 5.0) -> None:
        """Tests: wait for the flow thread to finish."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    # -- session bookkeeping ---------------------------------------------------
    def _begin(self, role: str, *, relay: dict[str, Any],
               code: str) -> dict[str, Any]:
        with self._lock:
            current = self._session
            if current is not None and current.get("status") not in self.FINAL:
                raise PairingError(E_PAIR_BUSY,
                                   "a connection is already in progress; "
                                   "cancel it first")
            self._decision = threading.Event()
            self._cancel = threading.Event()
            session = {"id": uuid.uuid4().hex[:12], "role": role,
                       "status": "starting", "code": code, "link": "",
                       "relay": dict(relay), "peer": None, "safety": "",
                       "circle_id": "", "error": "", "decision": "",
                       "created_at": int(self._clock()), "expires_at": 0}
            self._session = session
            return session

    def _set(self, session: dict[str, Any], **changes: Any) -> None:
        with self._lock:
            if self._session is not session:
                return
            session.update(changes)
            public = _public(session) or {}
            # The bus keeps a history (and the doctor export reads it): the
            # code itself never goes there.
            public.pop("code", None)
            public.pop("link", None)
        try:
            self.bus.publish("pair.updated", session=public)
        except Exception:
            pass

    def _run(self, flow: Callable[..., Any], session: dict[str, Any],
             slot: str, key: bytes) -> None:
        def target() -> None:
            try:
                asyncio.run(flow(session, slot, key))
            except PairingError as exc:
                self._finish_error(session, exc.code, exc.detail)
            except Exception as exc:  # pragma: no cover - last resort
                self._finish_error(session, E_PAIR_PROTOCOL, str(exc)[:200])

        thread = threading.Thread(target=target, name=f"pair-{session['role']}",
                                  daemon=True)
        self._thread = thread
        thread.start()

    def _finish_error(self, session: dict[str, Any], code: str,
                      detail: str) -> None:
        if session.get("status") in self.FINAL:
            return
        self._set(session, status="error", error=f"{code}: {detail}")

    def _remaining(self, session: dict[str, Any]) -> float:
        return float(session.get("expires_at") or 0) - self._clock()

    # -- host ------------------------------------------------------------------
    async def _host_flow(self, session: dict[str, Any], slot: str,
                         key: bytes) -> None:
        me = self.circles.node_id
        rendezvous = Rendezvous(session["relay"], timeout=self.timeout())
        try:
            opened = await rendezvous.open(slot, "host")
            if opened.get("type") != "rendezvous_open":
                raise _relay_refusal(opened)
            self._set(session, status="waiting")
            hello = None
            while hello is None:
                frame = await self._next(rendezvous, session)
                if frame is None:
                    return
                kind = frame.get("type")
                if kind == "rendezvous_guest":
                    await rendezvous.send(seal(key, {
                        "kind": "host", "v": 1, "node_id": me,
                        "name": self.circles.display_name()}))
                elif kind == "rendezvous_msg":
                    body = unseal(key, frame.get("body"))
                    if body.get("kind") == "hello":
                        hello = self._check_hello(body, slot)
                elif kind == "rendezvous_closed":
                    self._set(session, status="cancelled",
                              error="the other person closed the connection")
                    return
                elif kind == "error":
                    raise _relay_refusal(frame)
            peer = {"node_id": hello["node_id"], "name": hello["name"],
                    "label": label(hello["name"], hello["node_id"])}
            self._set(session, status="asking", peer=peer,
                      safety=safety_number(key, me, hello["node_id"]))
            decision = await self._await_decision(rendezvous, session)
            if decision != "accept":
                if decision == "decline":
                    await rendezvous.send(seal(key, {"kind": "declined", "v": 1}))
                    self._set(session, status="declined")
                return
            self._set(session, status="connecting")
            manifest = await asyncio.to_thread(
                self.circles.pair_add_member, session["relay"],
                hello["node_id"], hello["name"], hello.get("endpoints") or [])
            await self._await_push(manifest)
            await rendezvous.send(seal(key, {"kind": "welcome", "v": 1,
                                             "manifest": manifest}))
            self._set(session, status="connected",
                      circle_id=manifest["circle_id"])
            # The guest dials first; the host tries a moment later.
            self._connect_soon(session, hello["node_id"], delays=(4.0, 6.0, 10.0))
        finally:
            await rendezvous.close()

    def _check_hello(self, body: dict[str, Any], slot: str) -> dict[str, Any]:
        hello = body.get("hello")
        if not isinstance(hello, dict):
            raise PairingError(E_PAIR_PROTOCOL, "malformed connection request")
        node_id = str(hello.get("node_id") or "")
        if (hello.get("purpose") != PAIR_PURPOSE or hello.get("slot") != slot
                or not node_id or not verify_signed(node_id, hello)):
            raise PairingError(E_PAIR_PROTOCOL,
                               "the connection request is not signed for "
                               "this code")
        if node_id == self.circles.node_id:
            raise PairingError(E_PAIR_PROTOCOL, "this is your own code")
        name = re.sub(r"[\x00-\x1f\x7f]", "", str(hello.get("name") or "")
                      ).strip()[:MAX_PEER_NAME] or node_id[:12]
        endpoints = hello.get("endpoints")
        return {"node_id": node_id, "name": name,
                "endpoints": endpoints if isinstance(endpoints, list) else []}

    async def _next(self, rendezvous: Rendezvous,
                    session: dict[str, Any]) -> dict[str, Any] | None:
        """The next relay frame, or None when cancelled or expired."""
        while True:
            if self._cancel.is_set():
                self._set(session, status="cancelled")
                return None
            remaining = self._remaining(session)
            if remaining <= 0:
                self._set(session, status="expired")
                return None
            try:
                return await rendezvous.recv(min(0.5, remaining))
            except asyncio.TimeoutError:
                continue

    async def _await_decision(self, rendezvous: Rendezvous,
                              session: dict[str, Any]) -> str:
        while True:
            if self._decision.is_set():
                if self._cancel.is_set():
                    self._set(session, status="cancelled")
                    return "cancel"
                return str(session.get("decision") or "decline")
            remaining = self._remaining(session)
            if remaining <= 0:
                self._set(session, status="expired")
                return "expired"
            try:
                frame = await rendezvous.recv(min(0.3, remaining))
            except asyncio.TimeoutError:
                continue
            if frame.get("type") in ("rendezvous_closed", "error"):
                self._set(session, status="cancelled",
                          error="the other person closed the connection")
                return "gone"

    async def _await_push(self, manifest: dict[str, Any]) -> None:
        """Give the relay a moment to hold the new version before the guest
        registers; the guest retries anyway, so this never fails the flow."""
        node = getattr(self.circles, "node", None)
        if node is None or not hasattr(node, "relay_push_status"):
            return
        version = int(manifest.get("version") or 0)
        deadline = time.monotonic() + self.push_wait_s
        while time.monotonic() < deadline:
            try:
                current = (node.relay_push_status(manifest["circle_id"])
                           .get("current") or {})
            except Exception:
                return
            if int(current.get("acknowledged_version") or 0) >= version:
                return
            if current.get("status") == "refused":
                return
            await asyncio.sleep(0.25)

    # -- guest -----------------------------------------------------------------
    async def _guest_flow(self, session: dict[str, Any], slot: str,
                          key: bytes) -> None:
        me = self.circles.node_id
        rendezvous = Rendezvous(session["relay"], timeout=self.timeout())
        try:
            joined = await rendezvous.open(slot, "guest")
            if joined.get("type") != "rendezvous_joined":
                raise _relay_refusal(joined)
            hello = self.circles.signed_pair_hello(slot, PAIR_PURPOSE)
            await rendezvous.send(seal(key, {"kind": "hello", "v": 1,
                                             "hello": hello}))
            self._set(session, status="waiting_host")
            host_id = ""
            while True:
                frame = await self._next(rendezvous, session)
                if frame is None:
                    return
                kind = frame.get("type")
                if kind == "rendezvous_closed":
                    self._set(session, status="cancelled",
                              error="the other person closed the connection")
                    return
                if kind == "error":
                    raise _relay_refusal(frame)
                if kind != "rendezvous_msg":
                    continue
                body = unseal(key, frame.get("body"))
                what = body.get("kind")
                if what == "host":
                    host_id = str(body.get("node_id") or "")
                    name = re.sub(r"[\x00-\x1f\x7f]", "",
                                  str(body.get("name") or "")).strip()[:MAX_PEER_NAME]
                    self._set(session, peer={"node_id": host_id, "name": name,
                                             "label": label(name, host_id)},
                              safety=safety_number(key, me, host_id))
                elif what == "declined":
                    self._set(session, status="declined")
                    return
                elif what == "welcome":
                    manifest = body.get("manifest")
                    circle_id = await asyncio.to_thread(
                        self.circles.pair_join, manifest, host_id)
                    self._set(session, status="connected", circle_id=circle_id)
                    self._connect_soon(session, host_id, delays=(1.0, 3.0, 6.0))
                    return
        finally:
            await rendezvous.close()


def _connect_target(service: "PairingService", session: dict[str, Any],
                    node_id: str, delays: tuple[float, ...]) -> None:
    node = getattr(service.circles, "node", None)
    if node is None or not hasattr(node, "ensure_peer") or not node_id:
        return
    for delay in delays:
        time.sleep(delay)
        with service._lock:
            if service._session is not session:
                return
        peer = node.peers.get(node_id) if hasattr(node, "peers") else None
        if peer is None or not getattr(peer, "connected", False):
            try:
                peer = node._call(node.ensure_peer(node_id),
                                  timeout=service.timeout() + 20.0)
            except Exception:
                peer = None
        if peer is not None and getattr(peer, "connected", False):
            service._set(session, link_state={
                "transport": str(getattr(peer, "transport", "") or "direct"),
                "rtt_ms": getattr(peer, "rtt_ms", None)})
            return
    service._set(session, link_state={"transport": "unreachable",
                                      "rtt_ms": None})


def _public(session: dict[str, Any] | None) -> dict[str, Any] | None:
    if session is None:
        return None
    out = {k: session.get(k) for k in ("id", "role", "status", "peer", "safety",
                                       "circle_id", "error", "created_at",
                                       "expires_at", "link_state")}
    if session.get("role") == "host":
        out["code"] = session.get("code")
        out["link"] = session.get("link")
    return out


__all__ = ["PairingService", "PairingError", "new_code", "normalise_code",
           "derive", "seal", "unseal", "fingerprint", "label", "safety_number",
           "pair_link", "parse_pair_input", "Rendezvous", "json"]
