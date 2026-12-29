# SPDX-License-Identifier: AGPL-3.0-only
"""Swarmbly circle relay: register, pair, splice.  Asyncio, standard library.

The relay is a dumb, stateless-in-content byte pump between two circle
members.  It authenticates each member with an Ed25519 challenge, checks the
pair against the signed circle manifest it holds, and then copies bytes in
both directions.  The nodes' own TLS 1.3 session runs *through* that copy, so
the relay forwards ciphertext it cannot read.

Wire before the splice: 4-byte big-endian length + compact JSON.
Wire after the splice: the two peers' bytes, unchanged.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import secrets
import signal
import ssl
import sys
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .open_circles import OpenCircles, default_path as open_circles_path
from .rendezvous import RendezvousHub
from .enrolment import EnrolmentCode, EnrolmentStore, default_state_path
from .health import HealthServer
from .limits import CodeAttemptLimiter, LimitTracker, PushRateLimiter
from .manifest import (CircleManifest, ManifestError, ManifestStore,
                       document_circle_id, parse_manifest)
from .protocol import (MAX_ENROLMENT_CODE_BYTES, MAX_FRAME_BYTES,
                       PROTOCOL_VERSION, RelayError,
                       bootstrap_ack_frame, bootstrap_refused_frame,
                       challenge_frame, error_frame, frame_size,
                       manifest_ack_frame, manifest_refused_frame, read_frame,
                       registered_frame, verify_register_proof, write_frame)

log = logging.getLogger("swarmbly.relay")

# The relay only needs to see control frames; payload is spliced, never parsed.
PUMP_CHUNK = 64 * 1024
DEFAULT_MAX_MANIFEST_BYTES = 48 * 1024
DEFAULT_MAX_MANIFEST_FRAME_BYTES = 128 * 1024
DEFAULT_MANIFEST_PUSHES_PER_HOUR = 30


@dataclass
class RelayConfig:
    manifests: tuple[Path, ...] = ()
    certfile: Path | None = None
    keyfile: Path | None = None
    host: str = "0.0.0.0"
    port: int = 8765
    max_frame_bytes: int = MAX_FRAME_BYTES
    register_timeout: float = 10.0
    pair_timeout: float = 30.0
    idle_timeout: float = 300.0
    max_splices_per_member: int = 4
    bytes_per_day: int = 2 * 1024 ** 3
    max_connections: int = 1024
    max_manifest_bytes: int = DEFAULT_MAX_MANIFEST_BYTES
    max_manifest_frame_bytes: int = DEFAULT_MAX_MANIFEST_FRAME_BYTES
    manifest_pushes_per_hour: int = DEFAULT_MANIFEST_PUSHES_PER_HOUR
    statefile: Path | None = None
    max_code_failures: int = 8
    code_failure_window: float = 900.0
    status_host: str = "127.0.0.1"
    status_port: int = 0  # 0 disables; the CLI defaults to 8766
    # Protocol v3: circles of at most this many members may start without an
    # operator code (0 keeps the operator-only behaviour).
    open_circles: int = 0
    open_circles_per_source_per_day: int = 3
    open_circles_max: int = 200
    # Protocol v3: pairing rendezvous slots (in memory only).
    rendezvous_ttl: float = 900.0
    rendezvous_max_slots: int = 256
    logger: logging.Logger | None = None


@dataclass(eq=False)
class Session:
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    peer: str
    peer_host: str = "?"
    circle_id: str = ""
    node_id: str = ""
    authenticated: bool = False
    challenge: bytes | None = None
    pair: "PairState | None" = None
    in_splice: bool = False
    closed: bool = False
    bootstrap_code_id: str = ""
    open_bootstrap: bool = False


@dataclass
class PairState:
    pair_id: str
    initiator: Session
    responder: Session
    accepted: asyncio.Event = field(default_factory=asyncio.Event)
    started: asyncio.Event = field(default_factory=asyncio.Event)
    failed: bool = False
    error: str = ""
    idle: bool = False
    limit_hit: bool = False
    bytes: int = 0
    last_activity: float = 0.0


class RelayServer:
    def __init__(self, config: RelayConfig, store: ManifestStore | None = None) -> None:
        self.config = config
        self.log = config.logger or log
        self.store = store or ManifestStore(list(config.manifests))
        self.limits = LimitTracker(
            max_splices_per_member=config.max_splices_per_member,
            bytes_per_day=config.bytes_per_day)
        self.push_limits = PushRateLimiter(config.manifest_pushes_per_hour)
        self.code_limits = CodeAttemptLimiter(
            config.max_code_failures, config.code_failure_window)
        state_path = config.statefile or default_state_path(config.manifests)
        self.enrolments = EnrolmentStore(state_path) if state_path else None
        self.open_circles = OpenCircles(
            open_circles_path(state_path), max_members=config.open_circles,
            per_source_per_day=config.open_circles_per_source_per_day,
            max_total=config.open_circles_max)
        self.rendezvous = RendezvousHub(
            ttl=config.rendezvous_ttl, max_slots=config.rendezvous_max_slots,
            code_limits=self.code_limits, log=self.log)
        self.port = config.port
        self._server: asyncio.Server | None = None
        self._health: HealthServer | None = None
        self._started_at: float | None = None
        self._sessions: set[Session] = set()
        self._by_node: dict[tuple[str, str], set[Session]] = defaultdict(set)
        self._pairs: dict[str, PairState] = {}
        self._tasks: set[asyncio.Task] = set()
        self._manifest_lock = asyncio.Lock()

    # -- lifecycle ---------------------------------------------------------
    async def start(self) -> None:
        if self.config.certfile is None or self.config.keyfile is None:
            raise ValueError("the relay requires a TLS certificate and key")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(str(self.config.certfile), str(self.config.keyfile))
        if not self.store.all():
            self.store.reload(force=True)
        self._started_at = time.monotonic()
        self._server = await asyncio.start_server(
            self._handle, self.config.host, self.config.port, ssl=context,
            ssl_handshake_timeout=max(1.0, self.config.register_timeout),
            reuse_address=True)
        sockets = self._server.sockets or []
        if sockets:
            self.port = sockets[0].getsockname()[1]
        self.log.info("relay listening host=%s port=%d circles=%d",
                      self.config.host, self.port, len(self.store.all()))
        if self.config.status_port:
            self._health = HealthServer(self.config.status_host,
                                        self.config.status_port,
                                        self.status_payload)
            self._health.start()

    async def stop(self) -> None:
        health, self._health = self._health, None
        if health is not None:
            health.stop()
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
            self._server = None
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        for session in list(self._sessions):
            await self._close_session(session)
        self._pairs.clear()
        self.log.info("relay stopped")

    async def __aenter__(self) -> "RelayServer":
        await self.start()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.stop()

    # -- connections -------------------------------------------------------
    async def _handle(self, reader: asyncio.StreamReader,
                      writer: asyncio.StreamWriter) -> None:
        peer = self._peer_name(writer)
        if len(self._sessions) >= self.config.max_connections:
            self.log.warning("connection refused: relay busy peer=%s", peer)
            writer.close()
            return
        session = Session(reader=reader, writer=writer, peer=peer,
                          peer_host=self._peer_host(writer))
        self._sessions.add(session)
        try:
            first = await read_frame(session.reader,
                                     max_bytes=self.config.max_frame_bytes,
                                     timeout=self.config.register_timeout)
            if first.get("type") == "rendezvous":
                await self.rendezvous.serve(session.reader, session.writer,
                                            session.peer_host, first)
                return
            await self._register(session, first)
            await self._control_loop(session)
        except RelayError as exc:
            self.log.info("relay error peer=%s code=%s", peer, exc.code)
            await self._safe_error(session, exc.code, exc.message)
        except (asyncio.IncompleteReadError, asyncio.TimeoutError,
                ConnectionError, ssl.SSLError) as exc:
            self.log.debug("connection ended peer=%s reason=%s", peer, exc)
        except asyncio.CancelledError:
            raise
        except Exception:  # never take the listener down for one connection
            self.log.exception("unexpected relay error peer=%s", peer)
        finally:
            if not session.in_splice:
                await self._close_session(session)

    @staticmethod
    def _enrolment_enabled(store: EnrolmentStore | None) -> bool:
        """An absent state file means the operator has not issued codes yet.

        Returning ``unknown_circle`` in that case is the old, compatible
        refusal; the first ``issue-code`` creates the file and the running
        relay sees it on the next attempt.
        """
        return store is not None and store.path.exists()

    def _check_enrolment(self, session: Session,
                         frame: dict[str, Any]) -> EnrolmentCode:
        """Validate a one-time code before spending a challenge on it."""
        assert self.enrolments is not None
        source = session.peer_host
        if self.code_limits.blocked(source):
            self.log.info("enrolment refused source=%s code=code_rate_limited",
                          source)
            raise RelayError("code_rate_limited",
                             "too many failed enrolment attempts from this source")
        code = frame.get("enrolment_code")
        if (not isinstance(code, str) or not code.strip()
                or len(code.encode("utf-8")) > MAX_ENROLMENT_CODE_BYTES):
            self.code_limits.failure(source)
            self.log.info("enrolment refused source=%s code=missing", source)
            raise RelayError("enrolment_required",
                             "this circle is not served; an operator enrolment "
                             "code is required")
        record = self.enrolments.find(code)
        if record is None or not record.active():
            self.code_limits.failure(source)
            self.log.info("enrolment refused source=%s code=bad_code", source)
            raise RelayError("bad_enrolment_code",
                             "the enrolment code is invalid, used, revoked or expired")
        self.log.info("enrolment code accepted source=%s code_id=%s",
                      source, record.id[:8])
        return record

    async def _register(self, session: Session,
                        frame: dict[str, Any] | None = None) -> None:
        if frame is None:
            frame = await read_frame(session.reader,
                                     max_bytes=self.config.max_frame_bytes,
                                     timeout=self.config.register_timeout)
        if frame.get("type") != "register":
            raise RelayError("expected_register")
        circle_id = str(frame.get("circle_id") or "")
        node_id = str(frame.get("node_id") or "")
        self.store.reload()
        manifest = self.store.get(circle_id)
        bootstrap_record: EnrolmentCode | None = None
        open_bootstrap = False
        if manifest is None:
            presented = frame.get("enrolment_code")
            if (self.open_circles.enabled
                    and not (isinstance(presented, str) and presented.strip())):
                allowed, reason = self.open_circles.may_start(session.peer_host)
                if not allowed:
                    self.log.info("open circle refused source=%s reason=%s",
                                  session.peer_host, reason)
                    raise RelayError("open_limit", reason)
                open_bootstrap = True
            elif not self._enrolment_enabled(self.enrolments):
                raise RelayError("unknown_circle")
            else:
                bootstrap_record = self._check_enrolment(session, frame)
        else:
            if not manifest.contains(node_id):
                raise RelayError("not_a_member")
            if manifest.expired():
                raise RelayError("manifest_expired")
        if not self.limits.can_register(node_id):
            raise RelayError("limit_bytes")

        nonce = secrets.token_bytes(32)
        session.circle_id = circle_id
        session.node_id = node_id
        session.challenge = nonce
        await write_frame(session.writer, challenge_frame(nonce))

        proof = await read_frame(session.reader, max_bytes=self.config.max_frame_bytes,
                                 timeout=self.config.register_timeout)
        if proof.get("type") != "register_proof":
            raise RelayError("expected_register_proof")
        if session.challenge is None:
            raise RelayError("challenge_reused")
        signature = proof.get("signature") or proof.get("sig")
        if not isinstance(signature, str) or not verify_register_proof(
                circle_id, node_id, session.challenge, signature):
            raise RelayError("bad_register_proof")
        session.challenge = None
        session.authenticated = True
        if bootstrap_record is not None:
            session.bootstrap_code_id = bootstrap_record.id
        session.open_bootstrap = open_bootstrap
        if not open_bootstrap:
            # An open bootstrap session is not reachable for pairing: it
            # must send its first manifest at once or it is closed.
            self._by_node[(circle_id, node_id)].add(session)
        await write_frame(session.writer, registered_frame(
            circle_id, node_id,
            bootstrap_required=bootstrap_record is not None or open_bootstrap))
        self.log.info("register circle=%s node=%s peer=%s bootstrap=%s",
                      self._short(circle_id), self._short(node_id), session.peer,
                      "code" if bootstrap_record is not None
                      else "open" if open_bootstrap else "no")

    async def _control_loop(self, session: Session) -> None:
        # A manifest push may legitimately exceed the 64 KiB control-frame cap;
        # it is read under a separate, larger bound and then checked against
        # ``max_manifest_bytes`` so an oversize manifest gets ``too_large``.
        read_limit = max(self.config.max_frame_bytes,
                         self.config.max_manifest_frame_bytes,
                         self.config.max_manifest_bytes + 4096)
        if session.open_bootstrap:
            frame = await read_frame(session.reader, max_bytes=read_limit,
                                     timeout=self.config.register_timeout)
            if frame.get("type") != "bootstrap_manifest":
                raise RelayError("bootstrap_expected",
                                 "an open circle must send its first manifest")
            await self._open_bootstrap(session, frame)
            if session.open_bootstrap:
                return  # refused: the session ends
            self._by_node[(session.circle_id, session.node_id)].add(session)
        while not session.in_splice and not session.closed:
            try:
                frame = await read_frame(
                    session.reader, max_bytes=read_limit,
                    timeout=max(self.config.idle_timeout,
                                self.config.pair_timeout + 5.0, 30.0))
            except asyncio.TimeoutError:
                return
            kind = frame.get("type")
            if kind == "manifest_update":
                await self._manifest_update(session, frame)
                continue
            if kind == "bootstrap_manifest":
                await self._bootstrap_manifest(session, frame)
                continue
            if frame_size(frame) > self.config.max_frame_bytes:
                raise RelayError("bad_frame",
                                 f"frame too large: {frame_size(frame)} bytes")
            if kind == "pair":
                await self._request_pair(session, frame)
            elif kind == "pair_accept":
                await self._accept_pair(session, frame)
            elif kind == "ping":
                await write_frame(session.writer, {"type": "pong"})
            elif kind == "close":
                return
            else:
                raise RelayError("unknown_message", str(kind))

    # -- operator enrolment bootstrap -------------------------------------
    def _install_bootstrap(
            self, session: Session, document: dict[str, Any], circle_id: str
    ) -> tuple[str, str, CircleManifest | None]:
        """Validate and install the first manifest of a circle.

        Called under ``_manifest_lock``.  Authority comes from the one-time
        code plus the Ed25519 registration key: the document's signature must
        verify and its owner must be the registered node.  A code is consumed
        only after the manifest has been written; a failed write releases it.
        """
        self.store.reload()
        if self.store.get(circle_id) is not None:
            return ("circle_exists",
                    "the relay already serves this circle; push a new version",
                    None)
        if self.enrolments is None:
            return ("not_bootstrap", "enrolment is not configured", None)
        entry = self.enrolments.get(session.bootstrap_code_id)
        if entry is None or not entry.active():
            return ("code_unusable",
                    "the enrolment code is used, revoked or expired", None)
        try:
            parsed = parse_manifest(document, source="bootstrap")
        except ManifestError as exc:
            code = "expired" if exc.code == "manifest_expired" else "bad_signature"
            return (code, exc.message, None)
        if parsed.owner_node_id != session.node_id:
            return ("owner_mismatch",
                    "the manifest owner must be the node that registered", None)
        if parsed.circle_id != circle_id:
            return ("circle_mismatch", "the manifest names another circle", None)
        if (entry.max_members is not None
                and len(parsed.members) > entry.max_members):
            return ("too_many_members",
                    f"this code allows at most {entry.max_members} members", None)
        used = self.enrolments.mark_used(
            entry.id, circle_id=circle_id, node_id=session.node_id)
        if used is None:
            return ("code_unusable",
                    "the enrolment code is used, revoked or expired", None)
        try:
            self.store.commit(parsed, document)
        except (OSError, ManifestError) as exc:
            self.enrolments.release(entry.id)
            self.log.exception("bootstrap could not be persisted circle=%s",
                               self._short(circle_id))
            return ("persist_failed", str(exc), None)
        return ("", "", parsed)

    async def _bootstrap_manifest(self, session: Session,
                                  frame: dict[str, Any]) -> None:
        document = frame.get("manifest")
        code_id = session.bootstrap_code_id
        if not code_id:
            await self._refuse_bootstrap(session, "not_bootstrap",
                                         "this connection did not present an "
                                         "enrolment code")
            return
        if not isinstance(document, dict):
            await self._fail_bootstrap(session, "bad_signature",
                                       "bootstrap_manifest needs a signed "
                                       "manifest object")
            return
        circle_id = document_circle_id(document) or ""
        if not circle_id or circle_id != session.circle_id:
            await self._fail_bootstrap(session, "circle_mismatch",
                                       "the manifest names another circle")
            return
        if frame_size(document) > self.config.max_manifest_bytes:
            await self._fail_bootstrap(
                session, "too_large",
                f"manifest exceeds {self.config.max_manifest_bytes} bytes")
            return
        if self.code_limits.blocked(session.peer_host):
            await self._refuse_bootstrap(
                session, "code_rate_limited",
                "too many failed enrolment attempts from this source")
            return

        async with self._manifest_lock:
            code, message, parsed = self._install_bootstrap(
                session, document, circle_id)
        if code:
            await self._fail_bootstrap(session, code, message)
            return
        assert parsed is not None
        session.bootstrap_code_id = ""
        self.code_limits.success(session.peer_host)
        await write_frame(session.writer,
                          bootstrap_ack_frame(circle_id, parsed.version,
                                              len(parsed.members), code_id))
        self.log.info(
            "circle bootstrapped circle=%s version=%d node=%s members=%d code_id=%s",
            self._short(circle_id), parsed.version, self._short(session.node_id),
            len(parsed.members), code_id[:8])

    # -- open small circles (protocol v3) ---------------------------------
    def _install_open_bootstrap(
            self, session: Session, document: dict[str, Any]
    ) -> tuple[str, str, CircleManifest | None]:
        """Validate and install the first manifest of an open circle.

        Called under ``_manifest_lock``.  Authority is the Ed25519
        registration alone: the document must verify, its owner must be the
        registered node and it may list at most ``open_circles`` members.
        """
        circle_id = session.circle_id
        self.store.reload()
        if self.store.get(circle_id) is not None:
            return ("circle_exists",
                    "the relay already serves this circle; push a new version",
                    None)
        if not isinstance(document, dict):
            return ("bad_signature", "bootstrap_manifest needs a signed "
                    "manifest object", None)
        if frame_size(document) > self.config.max_manifest_bytes:
            return ("too_large",
                    f"manifest exceeds {self.config.max_manifest_bytes} bytes",
                    None)
        if (document_circle_id(document) or "") != circle_id:
            return ("circle_mismatch", "the manifest names another circle", None)
        try:
            parsed = parse_manifest(document, source="bootstrap")
        except ManifestError as exc:
            code = "expired" if exc.code == "manifest_expired" else "bad_signature"
            return (code, exc.message, None)
        if parsed.owner_node_id != session.node_id:
            return ("owner_mismatch",
                    "the manifest owner must be the node that registered", None)
        cap = self.open_circles.max_members
        if len(parsed.members) > cap:
            return ("too_many_members",
                    f"open circles on this relay have at most {cap} members",
                    None)
        allowed, reason = self.open_circles.may_start(session.peer_host)
        if not allowed:
            return ("open_limit", reason, None)
        try:
            self.store.commit(parsed, document)
            self.open_circles.record(circle_id, session.peer_host)
        except (OSError, ManifestError) as exc:
            self.log.exception("open bootstrap could not be persisted circle=%s",
                               self._short(circle_id))
            return ("persist_failed", str(exc), None)
        return ("", "", parsed)

    async def _open_bootstrap(self, session: Session,
                              frame: dict[str, Any]) -> None:
        async with self._manifest_lock:
            code, message, parsed = self._install_open_bootstrap(
                session, frame.get("manifest"))
        if code:
            await self._refuse_bootstrap(session, code, message)
            return
        assert parsed is not None
        session.open_bootstrap = False
        await write_frame(session.writer,
                          bootstrap_ack_frame(session.circle_id, parsed.version,
                                              len(parsed.members), "open"))
        self.log.info(
            "open circle bootstrapped circle=%s version=%d node=%s members=%d",
            self._short(session.circle_id), parsed.version,
            self._short(session.node_id), len(parsed.members))

    async def _refuse_bootstrap(self, session: Session, code: str,
                                message: str = "") -> None:
        self.log.info("bootstrap refused circle=%s node=%s code=%s",
                      self._short(session.circle_id),
                      self._short(session.node_id), code)
        with contextlib.suppress(Exception):
            await write_frame(session.writer, bootstrap_refused_frame(
                code, message, session.bootstrap_code_id))

    async def _fail_bootstrap(self, session: Session, code: str,
                              message: str = "") -> None:
        """A bootstrap validation failure counts against the source."""
        self.code_limits.failure(session.peer_host)
        await self._refuse_bootstrap(session, code, message)

    # -- owner manifest push (D-023) --------------------------------------
    def _install_manifest(
            self, session: Session, document: dict[str, Any], circle_id: str
    ) -> tuple[str, str, CircleManifest | None, CircleManifest | None,
               set[str]]:
        """Validate and commit one push.  Returns ``(code, message, new, held,
        revoked)``; an empty code means the push was installed."""
        self.store.reload()
        held = self.store.get(circle_id)
        if held is None:
            return ("unknown_circle", "the relay does not serve this circle",
                    None, None, set())
        if circle_id != session.circle_id:
            return ("circle_mismatch",
                    "this connection is registered for another circle",
                    None, None, set())
        if held.owner_node_id != session.node_id:
            return ("not_owner", "only the current manifest owner may push",
                    None, None, set())
        if frame_size(document) > self.config.max_manifest_bytes:
            return ("too_large",
                    f"manifest exceeds {self.config.max_manifest_bytes} bytes",
                    None, None, set())
        if not self.push_limits.allow(session.node_id):
            return ("rate_limited", "too many manifest pushes this hour",
                    None, None, set())
        try:
            parsed = parse_manifest(document, source="push")
        except ManifestError as exc:
            code = ("expired" if exc.code == "manifest_expired"
                    else "bad_signature")
            return (code, exc.message, None, None, set())
        if parsed.owner_node_id != held.owner_node_id:
            return ("owner_change_refused",
                    "the owner cannot be changed by a push in this version",
                    None, None, set())
        cap = self.open_circles.cap_for(circle_id)
        if cap is not None and len(parsed.members) > cap:
            return ("too_many_members",
                    f"this open circle allows at most {cap} members",
                    None, None, set())
        if parsed.version <= held.version:
            return ("stale_version",
                    f"version {parsed.version} is not greater than {held.version}",
                    None, None, set())
        try:
            self.store.commit(parsed, document)
        except (OSError, ManifestError) as exc:
            self.log.exception("manifest push could not be persisted circle=%s",
                               self._short(circle_id))
            return ("persist_failed", str(exc), None, None, set())
        return "", "", parsed, held, held.members - parsed.members

    async def _manifest_update(self, session: Session,
                               frame: dict[str, Any]) -> None:
        """Validate and atomically install an owner-signed manifest version.

        Authority always comes from the manifest the relay already holds: the
        registered node must be that manifest's owner, and a document that
        changes the owner is refused.  The new document's own ``owner`` field
        is only used to verify its signature, never to grant the push.
        """
        document = frame.get("manifest")
        if not isinstance(document, dict):
            await self._refuse_manifest(session, "bad_signature",
                                        "manifest_update needs a signed manifest object")
            return
        circle_id = document_circle_id(document)
        if not circle_id:
            await self._refuse_manifest(session, "bad_signature",
                                        "manifest has no circle id")
            return

        async with self._manifest_lock:
            code, message, parsed, held, revoked = self._install_manifest(
                session, document, circle_id)
        if code:
            await self._refuse_manifest(session, code, message)
            return
        assert parsed is not None and held is not None

        await self._close_revoked(circle_id, revoked)
        await write_frame(session.writer,
                          manifest_ack_frame(circle_id, parsed.version,
                                             len(parsed.members)))
        self.log.info(
            "manifest push accepted circle=%s version=%d node=%s members=%d added=%d removed=%d",
            self._short(circle_id), parsed.version, self._short(session.node_id),
            len(parsed.members), len(parsed.members - held.members), len(revoked))

    async def _refuse_manifest(self, session: Session, code: str,
                               message: str = "") -> None:
        self.log.info("manifest push refused circle=%s node=%s code=%s",
                      self._short(session.circle_id),
                      self._short(session.node_id), code)
        with contextlib.suppress(Exception):
            await write_frame(session.writer,
                              manifest_refused_frame(code, message))

    async def _close_revoked(self, circle_id: str, revoked: set[str]) -> None:
        """Close every registration and splice of members no longer listed."""
        if not revoked:
            return
        closed = 0
        for session in list(self._sessions):
            if (session.closed or session.circle_id != circle_id
                    or session.node_id not in revoked):
                continue
            closed += 1
            pair = session.pair
            if session.in_splice or (pair is not None and pair.started.is_set()):
                # The splice task owns cleanup (pair release, close, detach);
                # closing the socket makes both pumps end now, which cuts the
                # peer's side of the splice too.
                with contextlib.suppress(Exception):
                    session.writer.close()
            else:
                await self._safe_error(session, "revoked",
                                       "member removed from the circle")
                await self._close_session(session)
        self.log.info("manifest revocation circle=%s sessions_closed=%d",
                      self._short(circle_id), closed)

    # -- pairing -----------------------------------------------------------
    def _idle_session(self, circle_id: str, node_id: str) -> Session | None:
        for candidate in self._by_node.get((circle_id, node_id), ()):
            if (candidate.authenticated and not candidate.in_splice
                    and candidate.pair is None and not candidate.closed):
                return candidate
        return None

    async def _request_pair(self, session: Session, frame: dict[str, Any]) -> None:
        peer_id = str(frame.get("peer_node_id") or "")
        circle_id = str(frame.get("circle_id") or session.circle_id)
        if not peer_id:
            raise RelayError("invalid_pair", "peer_node_id is required")
        if circle_id != session.circle_id:
            raise RelayError("circle_mismatch")
        self.store.reload()
        manifest = self.store.get(session.circle_id)
        if (manifest is None or not manifest.contains(session.node_id)
                or not manifest.contains(peer_id)):
            raise RelayError("not_a_member", "both nodes must be in this circle")
        if peer_id == session.node_id:
            raise RelayError("self_pair")
        responder = self._idle_session(session.circle_id, peer_id)
        if responder is None:
            raise RelayError("peer_not_connected")
        if not self.limits.reserve(session.node_id):
            raise RelayError("limit_splices", "concurrent splice limit reached")
        if not self.limits.reserve(peer_id):
            self.limits.release(session.node_id)
            raise RelayError("limit_splices", "concurrent splice limit reached")

        pair = PairState(pair_id=uuid.uuid4().hex, initiator=session, responder=responder)
        self._pairs[pair.pair_id] = pair
        session.pair = pair
        responder.pair = pair
        await write_frame(responder.writer, {
            "type": "pair_incoming", "pair_id": pair.pair_id,
            "from_node_id": session.node_id, "circle_id": session.circle_id})
        await write_frame(session.writer, {
            "type": "pair_wait", "pair_id": pair.pair_id,
            "peer_node_id": peer_id})
        try:
            await asyncio.wait_for(pair.accepted.wait(), self.config.pair_timeout)
        except asyncio.TimeoutError:
            await self._fail_pair(pair, "pair_timeout")
        if pair.failed:
            return

        await write_frame(session.writer, {
            "type": "paired", "pair_id": pair.pair_id, "role": "initiator",
            "peer_node_id": peer_id})
        await write_frame(responder.writer, {
            "type": "paired", "pair_id": pair.pair_id, "role": "responder",
            "peer_node_id": session.node_id})
        session.in_splice = True
        responder.in_splice = True
        pair.started.set()
        self._detach(session)
        self._detach(responder)
        task = asyncio.create_task(self._splice(pair))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _accept_pair(self, session: Session, frame: dict[str, Any]) -> None:
        pair = self._pairs.get(str(frame.get("pair_id") or ""))
        if pair is None or pair.responder is not session:
            raise RelayError("unknown_pair")
        if pair.failed:
            return
        if pair.accepted.is_set():
            raise RelayError("duplicate_pair_accept")
        pair.accepted.set()
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(pair.started.wait(), self.config.pair_timeout + 5.0)

    async def _fail_pair(self, pair: PairState, code: str) -> None:
        if pair.failed:
            return
        pair.failed = True
        pair.error = code
        self._pairs.pop(pair.pair_id, None)
        pair.accepted.set()
        pair.started.set()
        pair.initiator.pair = None
        pair.responder.pair = None
        self.limits.release(pair.initiator.node_id)
        self.limits.release(pair.responder.node_id)
        for target in (pair.initiator, pair.responder):
            await self._safe_error(target, code, "pair failed")
        self.log.info("pair failed pair=%s code=%s", pair.pair_id[:8], code)

    # -- splice ------------------------------------------------------------
    async def _splice(self, pair: PairState) -> None:
        first, second = pair.initiator, pair.responder
        pair.last_activity = asyncio.get_running_loop().time()
        self.log.info("splice start pair=%s a=%s b=%s",
                      pair.pair_id[:8], self._short(first.node_id),
                      self._short(second.node_id))
        tasks = [
            asyncio.create_task(
                self._pump(first.reader, second.writer, pair,
                           first.node_id, second.node_id)),
            asyncio.create_task(
                self._pump(second.reader, first.writer, pair,
                           second.node_id, first.node_id)),
        ]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            self._pairs.pop(pair.pair_id, None)
            first.pair = None
            second.pair = None
            self.limits.release(first.node_id)
            self.limits.release(second.node_id)
            await self._close_session(first)
            await self._close_session(second)
            self.log.info(
                "splice end pair=%s bytes=%d idle=%s limit=%s",
                pair.pair_id[:8], pair.bytes, pair.idle, pair.limit_hit)

    async def _pump(self, source: asyncio.StreamReader,
                    sink: asyncio.StreamWriter, pair: PairState,
                    from_node: str, to_node: str) -> None:
        loop = asyncio.get_running_loop()
        while True:
            remaining = self.config.idle_timeout - (loop.time() - pair.last_activity)
            if remaining <= 0:
                pair.idle = True
                return
            try:
                data = await asyncio.wait_for(source.read(PUMP_CHUNK), remaining)
            except asyncio.TimeoutError:
                if loop.time() - pair.last_activity < self.config.idle_timeout:
                    continue
                pair.idle = True
                return
            if not data:
                return
            pair.last_activity = loop.time()
            # Count before forwarding so a budget is a hard stop, not a report.
            if (not self.limits.add_bytes(from_node, len(data))
                    or not self.limits.add_bytes(to_node, len(data))):
                pair.limit_hit = True
                return
            self._record_forwarded(data)
            try:
                sink.write(data)
                await sink.drain()
            except (ConnectionError, RuntimeError):
                return
            pair.bytes += len(data)

    def _record_forwarded(self, data: bytes) -> None:
        """Test hook only; production intentionally keeps no payload bytes."""
        return None

    # -- cleanup -----------------------------------------------------------
    def _detach(self, session: Session) -> None:
        self._by_node.get((session.circle_id, session.node_id), set()).discard(session)

    async def _close_session(self, session: Session) -> None:
        if session.closed:
            return
        session.closed = True
        if session.pair is not None and not session.pair.failed:
            await self._fail_pair(session.pair, "peer_disconnected")
        self._sessions.discard(session)
        self._detach(session)
        with contextlib.suppress(Exception):
            session.writer.close()
        with contextlib.suppress(Exception):
            await session.writer.wait_closed()

    async def _safe_error(self, session: Session, code: str, message: str = "") -> None:
        if session.closed:
            return
        with contextlib.suppress(Exception):
            await write_frame(session.writer, error_frame(code, message))

    # -- metadata-only status ---------------------------------------------
    def status_payload(self) -> dict[str, Any]:
        """Health/status JSON without node ids, member lists or payloads."""
        now = time.monotonic()
        uptime = 0.0 if self._started_at is None else max(0.0, now - self._started_at)
        connected = {session.node_id for session in self._sessions
                     if (session.authenticated and not session.closed
                         and session.node_id)}
        splices = sum(1 for pair in self._pairs.values()
                      if pair.started.is_set() and not pair.failed)
        circles = sorted(self.store.all(), key=lambda item: item.circle_id)
        return {
            "status": "ok",
            "protocol_version": PROTOCOL_VERSION,
            "uptime_s": round(uptime, 1),
            "circles_served": len(circles),
            "members_connected": len(connected),
            "splices_active": splices,
            "pairing_codes_open": self.rendezvous.active(),
            "open_circles": {"enabled": self.open_circles.enabled,
                             "max_members": self.open_circles.max_members,
                             "served": self.open_circles.count()},
            "circles": [
                {"circle": circle.circle_id[:12],
                 "version": circle.version,
                 "members": len(circle.members)}
                for circle in circles
            ],
        }

    @staticmethod
    def _peer_host(writer: asyncio.StreamWriter) -> str:
        try:
            sock = writer.get_extra_info("peername")
            if sock:
                return str(sock[0])
        except Exception:
            pass
        return "?"

    @staticmethod
    def _peer_name(writer: asyncio.StreamWriter) -> str:
        try:
            sock = writer.get_extra_info("peername")
            if sock:
                return f"{sock[0]}:{sock[1]}"
        except Exception:
            pass
        return "?"

    @staticmethod
    def _short(value: str) -> str:
        return value[:12]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swarmbly-relay",
        description="Swarmbly circle relay (AGPL-3.0-only)")
    parser.add_argument("--manifest", action="append", required=True,
                        metavar="PATH",
                        help="signed manifest JSON, or a directory of *.json (repeatable)")
    parser.add_argument("--cert", required=True, metavar="PEM",
                        help="TLS certificate for the node-to-relay leg")
    parser.add_argument("--key", required=True, metavar="PEM",
                        help="TLS private key")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--max-splices", type=int, default=4,
                        help="concurrent splices per member (default 4)")
    parser.add_argument("--bytes-per-day", type=int, default=2 * 1024 ** 3,
                        help="forwarded bytes per member per UTC day")
    parser.add_argument("--idle-timeout", type=float, default=300.0,
                        help="seconds without bytes before a splice closes")
    parser.add_argument("--pair-timeout", type=float, default=30.0)
    parser.add_argument("--register-timeout", type=float, default=10.0)
    parser.add_argument("--manifest-pushes-per-hour", type=int,
                        default=DEFAULT_MANIFEST_PUSHES_PER_HOUR,
                        help="owner manifest pushes allowed per node per UTC hour")
    parser.add_argument("--max-manifest-bytes", type=int,
                        default=DEFAULT_MAX_MANIFEST_BYTES,
                        help="maximum size of one signed manifest document")
    parser.add_argument("--state", type=Path, default=None, metavar="JSON",
                        help="operator enrolment state file (default: next to "
                             "the first --manifest)")
    parser.add_argument("--max-code-failures", type=int, default=8,
                        help="failed enrolment attempts per source before refusal")
    parser.add_argument("--code-failure-window", type=float, default=900.0,
                        help="window in seconds for failed enrolment attempts")
    parser.add_argument("--open-circles", type=int, default=0, metavar="N",
                        help="let circles of at most N members start without "
                             "an operator code (default 0: off)")
    parser.add_argument("--open-circles-per-source", type=int, default=3,
                        help="new open circles per source address per day")
    parser.add_argument("--open-circles-max", type=int, default=200,
                        help="open circles this relay serves in total")
    parser.add_argument("--pairing-ttl", type=float, default=900.0,
                        help="seconds a pairing code stays open (default 900)")
    parser.add_argument("--status-host", default="127.0.0.1",
                        help="loopback address for the health/status endpoint")
    parser.add_argument("--status-port", type=int, default=8766,
                        help="health/status HTTP port on --status-host (0 disables)")
    parser.add_argument("--log-level", default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


async def _serve(config: RelayConfig, stop: asyncio.Event) -> None:
    async with RelayServer(config) as server:
        loop = asyncio.get_running_loop()
        for signum in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(signum, stop.set)
        await stop.wait()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stderr)
    config = RelayConfig(
        manifests=tuple(Path(path) for path in args.manifest),
        certfile=Path(args.cert),
        keyfile=Path(args.key),
        host=args.host,
        port=args.port,
        max_splices_per_member=args.max_splices,
        bytes_per_day=args.bytes_per_day,
        idle_timeout=args.idle_timeout,
        pair_timeout=args.pair_timeout,
        register_timeout=args.register_timeout,
        manifest_pushes_per_hour=args.manifest_pushes_per_hour,
        max_manifest_bytes=args.max_manifest_bytes,
        statefile=Path(args.state) if args.state else None,
        max_code_failures=args.max_code_failures,
        code_failure_window=args.code_failure_window,
        status_host=args.status_host,
        status_port=args.status_port,
        open_circles=args.open_circles,
        open_circles_per_source_per_day=args.open_circles_per_source,
        open_circles_max=args.open_circles_max,
        rendezvous_ttl=args.pairing_ttl,
        logger=logging.getLogger("swarmbly.relay"))
    try:
        asyncio.run(_serve(config, asyncio.Event()))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
