#!/usr/bin/env python3
"""Off-LAN relay test for two computers (or one, with ``--loopback``).

The script drives a *test* circle through the real relay: owner and member
register, pair, run a real TLS 1.3 session through the splice and exchange a
few canned tasks.  Every report contains counts, timings and names only; it
never contains a prompt, an answer, a document or a member list.

Two modes:

* ``--loopback`` starts a relay on one machine, issues an operator enrolment
  code, bootstraps a fictitious circle and runs both roles.  It needs only the
  relay dependencies (``cryptography``) and is what CI runs.
* ``--role owner --relay HOST:PORT --pin SHA-256 --enrolment-code CODE`` and
  ``--role member --invite <code>`` run on two computers and the beta relay.
  With ``--app-url``/``--app-token``/``--app-data-dir`` the script also uses
  the App's local API to create the circle, invite, approve and exchange real
  tasks; otherwise it uses disposable test identities and the relay client.

The invitation is printed once as ``SWARMBLY-OFFLAN-INVITE:<base64url>``.
It contains the relay address, the certificate pin and the signed manifest of
a disposable test circle; it is not a production invitation.  Without the App
the owner also puts a **disposable test member key** in the invitation so the
second computer can join; never reuse that mode for a real circle.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import datetime as dt
import hashlib
import json
import os
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from relay.client import RelayAddress, RelayClient, RelayRefused  # noqa: E402
from relay.enrolment import EnrolmentStore  # noqa: E402
from relay.manifest import document_circle_id, parse_manifest  # noqa: E402
from relay.protocol import b64url, b64url_decode, canonical_bytes  # noqa: E402
from relay.server import RelayConfig, RelayServer  # noqa: E402
from relay.tls import TLSStream  # noqa: E402

INVITE_PREFIX = "SWARMBLY-OFFLAN-INVITE:"
TEST_CIRCLE_NAME = "offlan-test-circle"
TEST_MEMBER_NAME = "offlan-test-member"
TEST_TASKS = 3
TASK_TIMEOUT = 30.0


# --------------------------------------------------------------------------- crypto
@dataclass
class Identity:
    node_id: str
    private: Any

    def sign(self, data: bytes) -> bytes:
        return self.private.sign(data)


def make_identity() -> Identity:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519

    key = ed25519.Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return Identity(node_id=b64url(public), private=key)


def load_app_identity(data_dir: str | Path) -> Identity:
    """Load the App's persistent Ed25519 key for the owner bootstrap.

    This is only used by ``--role owner`` on the owner's own computer, to
    present the App's first signed manifest over the relay's normal
    authenticated registration.  The key is read, never copied or logged.
    """
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519

    path = Path(data_dir) / "identity" / "node_key"
    private = serialization.load_ssh_private_key(path.read_bytes(), password=None)
    if not isinstance(private, ed25519.Ed25519PrivateKey):
        raise OffLanError(f"{path} is not an Ed25519 key")
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return Identity(node_id=b64url(public), private=private)


def _pem_private(identity: Identity) -> str:
    from cryptography.hazmat.primitives import serialization

    raw = identity.private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.OpenSSH,
        serialization.NoEncryption())
    return base64.b64encode(raw).decode("ascii")


def _load_private(text: str) -> Identity:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519

    raw = base64.b64decode(text.encode("ascii"))
    private = serialization.load_ssh_private_key(raw, password=None)
    if not isinstance(private, ed25519.Ed25519PrivateKey):
        raise OffLanError("invitation does not contain an Ed25519 key")
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return Identity(node_id=b64url(public), private=private)


def make_cert(directory: Path, name: str) -> tuple[Path, Path, str]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    directory.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, name),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Swarmbly off-LAN test"),
    ])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(subject).issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(days=1))
            .not_valid_after(now + dt.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None),
                           critical=True)
            .sign(key, hashes.SHA256()))
    cert_path = directory / f"{name}.pem"
    key_path = directory / f"{name}-key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    pin = hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()
    return cert_path, key_path, pin


def server_tls_context(cert: Path, key: Path) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(str(cert), str(key))
    return context


def client_tls_context() -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


class OffLanError(RuntimeError):
    pass


# --------------------------------------------------------------------------- invitation
def encode_invitation(payload: dict[str, Any]) -> str:
    return b64url(canonical_bytes(payload))


def decode_invitation(text: str) -> dict[str, Any]:
    text = str(text or "").strip()
    if text.startswith(INVITE_PREFIX):
        text = text[len(INVITE_PREFIX):].strip()
    try:
        payload = json.loads(b64url_decode(text))
    except (ValueError, UnicodeDecodeError) as exc:
        raise OffLanError("the invitation is not a valid off-LAN code") from exc
    if not isinstance(payload, dict) or payload.get("type") != "swarmbly-offlan":
        raise OffLanError("the invitation has the wrong type")
    for key in ("circle_id", "circle_name", "owner", "relay", "manifest"):
        if not payload.get(key):
            raise OffLanError(f"the invitation has no {key}")
    relay = payload["relay"]
    if not isinstance(relay, dict) or not relay.get("host") or not relay.get("port"):
        raise OffLanError("the invitation has no usable relay address")
    return payload


APP_INVITATION_PREFIX = "SWC1."


def decode_app_invitation(text: str) -> dict[str, Any]:
    """Read the App's signed invitation just enough to name the circle/relay."""
    text = str(text or "").strip()
    if text.startswith(INVITE_PREFIX):
        text = text[len(INVITE_PREFIX):].strip()
    try:
        if text.startswith(APP_INVITATION_PREFIX):
            # App 0.9: "SWC1." + base64url of zlib-compressed canonical JSON
            payload = json.loads(zlib.decompress(
                b64url_decode(text[len(APP_INVITATION_PREFIX):])).decode("utf-8"))
        else:
            payload = json.loads(b64url_decode(text))
    except (ValueError, UnicodeDecodeError, zlib.error) as exc:
        raise OffLanError("the App invitation is not valid base64url JSON") from exc
    if not isinstance(payload, dict) or payload.get("type") != "circle_invitation":
        raise OffLanError("the App invitation has the wrong type")
    if not payload.get("circle_id") or not isinstance(payload.get("relay"), dict):
        raise OffLanError("the App invitation has no circle or relay")
    return payload


def relay_address(endpoint: dict[str, Any]) -> RelayAddress:
    pin = str(endpoint.get("tls_cert_sha256") or "").lower()
    if len(pin) != 64 or any(char not in "0123456789abcdef" for char in pin):
        raise OffLanError("the relay certificate pin must be a 64-hex SHA-256")
    return RelayAddress(str(endpoint["host"]), int(endpoint["port"]), pin)


# --------------------------------------------------------------------------- tasks
def fictitious_items(count: int) -> list[str]:
    words = ("river gauge", "orchard row", "lighthouse", "ferry ticket",
             "weather log", "seed packet")
    return [f"{words[index % len(words)]} #{index + 1}" for index in range(count)]


class CannedModel:
    """A deterministic stand-in for a model; never written to the report."""

    def answer(self, prompt: str) -> str:
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:10]
        return f"canned-result-{digest}"


def canned_answer(prompt: str) -> str:
    return CannedModel().answer(prompt)


async def _read_line(stream: TLSStream) -> bytes:
    buffer = bytearray()
    while b"\n" not in buffer:
        chunk = await asyncio.wait_for(stream.recv(4096), TASK_TIMEOUT)
        if not chunk:
            raise OffLanError("the inner TLS stream closed before a full task")
        buffer.extend(chunk)
    line, _, rest = bytes(buffer).partition(b"\n")
    if rest:
        # The test protocol sends one request at a time; a peer that pipelines
        # is a bug, not a valid input.
        raise OffLanError("unexpected pipelined task bytes")
    return line


async def _send_json(stream: TLSStream, message: dict[str, Any]) -> int:
    raw = canonical_bytes(message) + b"\n"
    await stream.sendall(raw)
    return len(raw)


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return round(ordered[index], 1)


# --------------------------------------------------------------------------- reports
def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z")


def _short(value: str) -> str:
    return str(value or "")[:12]


def report_payload(*, role: str, mode: str, circle_id: str, circle_name: str,
                   member_name: str, owner_id: str, member_id: str,
                   relay: RelayAddress, handshake_ms: float,
                   registration_ms: float, latencies: list[float],
                   sent: int, received: int, nonmember_refused: bool | None,
                   tasks: int, connection_path: str = "relay",
                   extra: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": "swarmbly.offlan.report/1",
        "generated_at": _now(),
        "role": role,
        "mode": mode,
        "connection_path": connection_path,
        "circle": {
            "id": _short(circle_id),
            "name": circle_name,
            "owner": _short(owner_id),
            "member": _short(member_id),
            "member_name": member_name,
        },
        "relay_hop": {
            "transport": "relay",
            "host": relay.host,
            "port": relay.port,
            "pin_sha256_prefix": relay.tls_fingerprint[:16],
            "listed": True,
        },
        "handshake_ms": round(handshake_ms, 1),
        "registration_ms": round(registration_ms, 1),
        "tasks": tasks,
        "task_latency_ms": [round(value, 1) for value in latencies],
        "task_latency_p50_ms": _percentile(latencies, 0.5),
        "task_latency_p95_ms": _percentile(latencies, 0.95),
        "bytes": {"sent": sent, "received": received},
        "receipt": {
            "circle_id": _short(circle_id),
            "circle_name": circle_name,
            "member_name": member_name,
            "relay_hop": f"{relay.host}:{relay.port}",
        },
        "nonmember_refused": nonmember_refused,
        "content": "none: counts, timings, names and short prefixes only",
    }
    if extra:
        payload.update(extra)
    return payload


def markdown_report(report: dict[str, Any]) -> str:
    circle = report.get("circle") or {}
    relay = report.get("relay_hop") or {}
    bytes_ = report.get("bytes") or {}
    lines = [
        "# Off-LAN relay test",
        "",
        f"- generated: {report.get('generated_at')}",
        f"- mode: {report.get('mode')}",
        f"- role: {report.get('role')}",
        f"- connection path: {report.get('connection_path')}",
        f"- circle: {circle.get('name')} ({circle.get('id')})",
        f"- member: {circle.get('member_name')} ({circle.get('member')})",
        f"- relay hop: {relay.get('host')}:{relay.get('port')} "
        f"(pin {relay.get('pin_sha256_prefix')}…)",
        f"- inner TLS handshake: {report.get('handshake_ms')} ms",
        f"- registration: {report.get('registration_ms')} ms",
        f"- tasks: {report.get('tasks')}",
        f"- task latency p50 / p95: {report.get('task_latency_p50_ms')} / "
        f"{report.get('task_latency_p95_ms')} ms",
        f"- application bytes: sent {bytes_.get('sent')}, "
        f"received {bytes_.get('received')}",
        f"- non-member refused: {report.get('nonmember_refused')}",
        "",
        "The report is content-free: no prompt, answer, document or member list.",
        "",
    ]
    return "\n".join(lines)


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
                    + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(markdown_report(report), encoding="utf-8")


# --------------------------------------------------------------------------- relay agents
async def _nonmember_refused(relay: RelayAddress, circle_id: str) -> bool:
    outsider = make_identity()
    client = RelayClient(relay, circle_id, outsider.node_id, outsider.sign,
                         timeout=5.0)
    try:
        await client.connect()
    except RelayRefused as exc:
        return exc.code in ("not_a_member", "unknown_circle", "manifest_expired")
    except Exception:
        return False
    finally:
        await client.close()
    return False


async def _owner_worker(client: RelayClient, *, tasks: int,
                        recording: dict[str, Any]) -> None:
    stream = await client.accept_pair()
    cert, key, _ = make_cert(recording["tmp"], "owner-node")
    tls = TLSStream(stream, server_tls_context(cert, key), server_side=True)
    started = time.monotonic()
    await tls.do_handshake()
    recording["handshake_ms"] = (time.monotonic() - started) * 1000.0
    recording["tls_version"] = tls.version()
    received = 0
    sent = 0
    for _ in range(tasks):
        line = await _read_line(tls)
        request = json.loads(line)
        received += len(line) + 1
        prompt = str(request.get("prompt") or "")
        answer = canned_answer(prompt)
        payload = {"id": request.get("id"), "answer": answer}
        sent += await _send_json(tls, payload)      # the replies count too (28 Dec 2026)
    recording["received"] = received
    recording["sent"] = sent
    await tls.close()


async def _member_tasks(client: RelayClient, *, owner_id: str, tasks: int,
                        recording: dict[str, Any]) -> None:
    stream = await client.pair(owner_id)
    cert, key, _ = make_cert(recording["tmp"], "member-node")
    tls = TLSStream(stream, client_tls_context(), server_side=False,
                    server_hostname="swarmbly-offlan")
    started = time.monotonic()
    await tls.do_handshake()
    recording["handshake_ms"] = (time.monotonic() - started) * 1000.0
    recording["tls_version"] = tls.version()
    latencies: list[float] = []
    sent = 0
    received = 0
    items = fictitious_items(tasks)
    for index, item in enumerate(items):
        request = {"id": index + 1, "prompt": item}
        sent += await _send_json(tls, request)
        request_started = time.monotonic()
        line = await _read_line(tls)
        latencies.append((time.monotonic() - request_started) * 1000.0)
        received += len(line) + 1
        reply = json.loads(line)
        if reply.get("id") != index + 1:
            raise OffLanError("the peer answered a different task id")
        if not str(reply.get("answer") or "").startswith("canned-result-"):
            raise OffLanError("the peer did not use the canned test answer")
    recording["latencies"] = latencies
    recording["sent"] = sent
    recording["received"] = received
    await tls.close()


# --------------------------------------------------------------------------- loopback
async def run_loopback(*, out: Path, tasks: int = TEST_TASKS,
                       third: bool = True, keep: bool = False) -> dict[str, Any]:
    """Run both roles and a local relay in one process; return the report."""
    work = Path(tempfile.mkdtemp(prefix="swarmbly-offlan-"))
    circles = work / "circles"
    circles.mkdir(parents=True, exist_ok=True)
    cert, key, pin = make_cert(work, "relay")
    address = RelayAddress("127.0.0.1", 8765, pin)
    config = RelayConfig(manifests=(circles,), certfile=cert, keyfile=key,
                         host="127.0.0.1", port=0,
                         statefile=work / "operator-state.json",
                         status_port=0)
    server = RelayServer(config)
    await server.start()
    address = RelayAddress("127.0.0.1", server.port, pin)
    store = EnrolmentStore(config.statefile)
    code, _ = store.issue(label=TEST_CIRCLE_NAME, ttl="1h", max_members=4)
    owner, member = make_identity(), make_identity()
    circle_id = "offlan-" + os.urandom(4).hex()
    relay_block = {"host": address.host, "port": address.port,
                   "tls_cert_sha256": pin}
    manifest_payload = {
        "circle_id": circle_id,
        "name": TEST_CIRCLE_NAME,
        "version": 1,
        "owner": owner.node_id,
        "members": [owner.node_id, member.node_id],
        "expires_at": (dt.datetime.now(dt.timezone.utc)
                       + dt.timedelta(days=1)).isoformat(),
        "relay": relay_block,
    }
    from relay.protocol import canonical_bytes as _canon

    document = {"manifest": manifest_payload,
                "sig": b64url(owner.sign(_canon(manifest_payload)))}
    owner_client = RelayClient(address, circle_id, owner.node_id, owner.sign,
                               timeout=10.0, pair_timeout=60.0,
                               enrolment_code=code, bootstrap_manifest=document)
    member_client = RelayClient(address, circle_id, member.node_id, member.sign,
                                timeout=10.0, pair_timeout=60.0)
    owner_recording: dict[str, Any] = {"tmp": work}
    member_recording: dict[str, Any] = {"tmp": work}
    started = time.monotonic()
    nonmember: bool | None = None
    try:
        await owner_client.connect()
        registration_ms = (time.monotonic() - started) * 1000.0
        invitation = encode_invitation({
            "type": "swarmbly-offlan",
            "v": 1,
            "mode": "loopback",
            "circle_id": circle_id,
            "circle_name": TEST_CIRCLE_NAME,
            "member_name": TEST_MEMBER_NAME,
            "owner": owner.node_id,
            "member": member.node_id,
            "member_key": _pem_private(member),
            "relay": relay_block,
            "manifest": document,
        })
        print(INVITE_PREFIX + invitation)
        owner_task = asyncio.create_task(_owner_worker(
            owner_client, tasks=tasks, recording=owner_recording))
        await member_client.connect()
        member_task = asyncio.create_task(_member_tasks(
            member_client, owner_id=owner.node_id, tasks=tasks,
            recording=member_recording))
        await asyncio.gather(owner_task, member_task)
        if third:
            nonmember = await _nonmember_refused(address, circle_id)
        reports = []
        peer_latencies = member_recording.get("latencies", [])
        for role, rec in (("owner", owner_recording), ("member", member_recording)):
            # Each role counts its own bytes; the member measures each
            # task round trip, and both reports carry those latencies.
            latencies = rec.get("latencies", []) or peer_latencies
            report = report_payload(
                role=role, mode="loopback", circle_id=circle_id,
                circle_name=TEST_CIRCLE_NAME, member_name=TEST_MEMBER_NAME,
                owner_id=owner.node_id, member_id=member.node_id,
                relay=address, handshake_ms=rec.get("handshake_ms", 0.0),
                registration_ms=registration_ms,
                latencies=latencies,
                # each role counts what it sent and received (28 Dec 2026)
                sent=int(rec.get("sent", 0)),
                received=int(rec.get("received", 0)),
                nonmember_refused=nonmember, tasks=tasks,
                extra={"tls_version": rec.get("tls_version", "")})
            reports.append(report)
            write_report(out / f"{role}-report.json", report)
        summary = {
            "schema": "swarmbly.offlan.summary/1",
            "mode": "loopback",
            "generated_at": _now(),
            "relay": {"host": address.host, "port": address.port,
                      "pin_sha256_prefix": pin[:16]},
            "circle": {"id": _short(circle_id), "name": TEST_CIRCLE_NAME},
            "reports": [report.get("role") for report in reports],
            "nonmember_refused": nonmember,
            "content": "none",
        }
        (out / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        (out / "summary.md").write_text(markdown_report(reports[0]), encoding="utf-8")
        return reports[0]
    finally:
        await owner_client.close()
        await member_client.close()
        await server.stop()
        if not keep:
            import shutil
            shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------- App local API
class AppAPI:
    """The small part of the App's local HTTP API this test needs."""

    def __init__(self, base: str, token: str, timeout: float = 30.0) -> None:
        parsed = urllib.parse.urlsplit(base)
        if not parsed.scheme or not parsed.hostname:
            raise OffLanError("--app-url must be an http(s) URL")
        self.base = base.rstrip("/")
        self.token = token
        self.timeout = timeout

    def call(self, method: str, path: str, body: Any = None,
             timeout: float | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        if self.token:
            request.add_header("X-Swarmbly-Token", self.token)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=timeout or self.timeout) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise OffLanError(f"{method} {path} failed: HTTP {exc.code} {detail}") from exc
        return json.loads(raw) if raw else None

    def get(self, path: str, **kw: Any) -> Any:
        return self.call("GET", path, **kw)

    def post(self, path: str, body: Any = None, **kw: Any) -> Any:
        return self.call("POST", path, body, **kw)

    def put(self, path: str, body: Any = None, **kw: Any) -> Any:
        return self.call("PUT", path, body, **kw)


def _wait(predicate: Callable[[], Any], timeout: float, interval: float = 0.25) -> Any:
    deadline = time.monotonic() + max(0.1, timeout)
    last: Any = None
    while time.monotonic() < deadline:
        try:
            last = predicate()
            if last:
                return last
        except Exception:
            last = None
        time.sleep(interval)
    return last


def _circle_view(app: AppAPI, circle_id: str) -> dict[str, Any]:
    payload = app.get("/api/circles") or {}
    for circle in payload.get("circles") or []:
        if circle.get("circle_id") == circle_id:
            return circle
    return {}


def _relay_status(app: AppAPI, circle_id: str) -> dict[str, Any]:
    view = _circle_view(app, circle_id)
    status = view.get("relay_status")
    return status if isinstance(status, dict) else {}


def _find_published_manifest(data_dir: Path, circle_id: str) -> dict[str, Any] | None:
    root = data_dir / "circles" / "relay-publish"
    candidates = sorted(root.glob("*.json"), key=lambda item: item.stat().st_mtime,
                        reverse=True) if root.is_dir() else []
    for path in candidates:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if document_circle_id(document) == circle_id:
            return document
    return None


def _receipt_rows(receipt: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for entry in receipt.get("envios") or []:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("clase") or "").lower() not in ("circle", "circulo", "círculo"):
            continue
        rows.append(entry)
    return rows


def _app_tasks(app: AppAPI, *, prompts: Iterable[str], timeout: float) -> dict[str, Any]:
    conversation = app.post("/api/conversations", {"mode": "lan"})
    conv_id = str(conversation.get("id") or "")
    if not conv_id:
        raise OffLanError("the App did not create a conversation")
    latencies: list[float] = []
    receipts: list[dict[str, Any]] = []
    for prompt in prompts:
        started = time.monotonic()
        sent = app.post(f"/api/conversations/{conv_id}/messages",
                        {"text": prompt, "mode": "lan", "allow_send": True}, timeout=60)
        message_id = (sent.get("assistant_message") or {}).get("id")
        final = None
        while time.monotonic() - started < timeout:
            time.sleep(0.5)
            for item in app.get(f"/api/conversations/{conv_id}/messages") or []:
                if item.get("id") == message_id and \
                        (item.get("meta") or {}).get("status") not in (None, "running"):
                    final = item
            if final is not None:
                break
        if final is None:
            raise OffLanError("the App task did not finish in time")
        latencies.append((time.monotonic() - started) * 1000.0)
        receipt = (final.get("meta") or {}).get("receipt") or {}
        if isinstance(receipt, dict):
            receipts.extend(_receipt_rows(receipt))
    sent_bytes = sum(int(row.get("bytes") or 0) for row in receipts)
    return {"latencies": latencies, "receipts": receipts,
            "sent": sent_bytes, "received": 0}


async def _app_owner(args: argparse.Namespace) -> dict[str, Any]:
    app = AppAPI(args.app_url, args.app_token)
    data_dir = Path(args.app_data_dir).expanduser()
    circle = app.post("/api/circles", {"name": TEST_CIRCLE_NAME})
    circle_id = str(circle.get("circle_id") or "")
    if not circle_id:
        raise OffLanError("the App did not create the test circle")
    owner_id = str((app.get("/api/circles") or {}).get("node_id") or "")
    address = _relay_from_args(args)
    app.post(f"/api/circles/{circle_id}/relay",
             {"relay": {"host": address.host, "port": address.port,
                        "tls_cert_sha256": address.tls_fingerprint}})
    document = _wait(lambda: _find_published_manifest(data_dir, circle_id),
                     timeout=30)
    if document is None:
        raise OffLanError(
            "the App did not publish its first signed manifest; set "
            "--app-data-dir to the owner's data directory")
    identity = load_app_identity(data_dir)
    client = RelayClient(address, circle_id, identity.node_id, identity.sign,
                         timeout=10.0, enrolment_code=args.enrolment_code)
    started = time.monotonic()
    try:
        await client.connect(manifest=document)
        registration_ms = (time.monotonic() - started) * 1000.0
    finally:
        await client.close()
    invitation = app.post(f"/api/circles/{circle_id}/invite",
                          {"endpoints": list(args.endpoint) or None})
    code = str(invitation.get("code") or "")
    if not code:
        raise OffLanError("the App did not produce an invitation")
    print(INVITE_PREFIX + code)
    print(f"circle={circle_id[:12]} owner={owner_id[:12]} "
          f"relay={address.host}:{address.port}")
    pending = _wait(lambda: (_circle_view(app, circle_id).get("pending_joins")),
                    timeout=args.timeout)
    if not pending:
        raise OffLanError("the member did not ask to join before the timeout")
    node_id = str(pending[0].get("node_id") or "")
    app.post(f"/api/circles/{circle_id}/requests/{urllib.parse.quote(node_id)}/approve",
             {"name": TEST_MEMBER_NAME})
    _wait(lambda: _relay_status(app, circle_id).get("status") in
          ("registered", "ready", "connected", "ok"), timeout=30)
    tasks = _app_tasks(app, prompts=fictitious_items(args.tasks),
                       timeout=args.timeout)
    member_name = ""
    view = _circle_view(app, circle_id)
    for member in view.get("members") or []:
        if member.get("node_id") == node_id:
            member_name = str(member.get("name") or "")
    receipt = tasks["receipts"][0] if tasks["receipts"] else {}
    transports = " ".join(str(row.get("transport") or "")
                          for row in tasks["receipts"]).lower()
    path = ("relay" if "relay" in transports
            else "direct" if "direct" in transports else "unknown")
    report = report_payload(
        role="owner", mode="app", circle_id=circle_id,
        connection_path=path,
        circle_name=TEST_CIRCLE_NAME, member_name=member_name or receipt.get("member_name", ""),
        owner_id=owner_id, member_id=node_id, relay=address,
        handshake_ms=0.0, registration_ms=registration_ms,
        latencies=tasks["latencies"], sent=tasks["sent"], received=tasks["received"],
        nonmember_refused=None, tasks=args.tasks,
        extra={"transport": str(receipt.get("transport") or ""),
               "app_task_receipts": len(tasks["receipts"])})
    write_report(Path(args.out) / "owner-report.json", report)
    return report


async def _app_member(args: argparse.Namespace) -> dict[str, Any]:
    app = AppAPI(args.app_url, args.app_token)
    raw_invite = args.invite
    if raw_invite.startswith(INVITE_PREFIX):
        raw_invite = raw_invite[len(INVITE_PREFIX):].strip()
    decoded = decode_app_invitation(raw_invite)
    circle_id = str(decoded["circle_id"])
    address = relay_address(decoded["relay"])
    app.post("/api/circles/accept", {"code": raw_invite,
                                     "name": TEST_MEMBER_NAME,
                                     "endpoints": list(args.endpoint)})
    view = _wait(lambda: _circle_view(app, circle_id), timeout=args.timeout)
    if not view:
        raise OffLanError("the App did not list the circle before the timeout")
    member_id = str((app.get("/api/circles") or {}).get("node_id") or "")
    mono = app.get("/api/monitor") or {}
    contribution = mono.get("contribution") if isinstance(mono, dict) else {}
    contribution = contribution if isinstance(contribution, dict) else {}
    relay_status = _relay_status(app, circle_id)
    path = "relay" if relay_status.get("status") else "unknown"
    report = report_payload(
        role="member", mode="app", circle_id=circle_id,
        connection_path=path,
        circle_name=str(decoded.get("circle_name") or TEST_CIRCLE_NAME),
        member_name=TEST_MEMBER_NAME, owner_id=str(decoded.get("owner") or ""),
        member_id=member_id, relay=address, handshake_ms=0.0,
        registration_ms=0.0, latencies=[], sent=0,
        received=int(contribution.get("bytes_transferred", {}).get("out") or 0)
        if isinstance(contribution.get("bytes_transferred"), dict) else 0,
        nonmember_refused=None, tasks=0,
        extra={"relay_status": relay_status,
               "tasks_served": int(contribution.get("tasks_served") or 0),
               "note": "member measured the App counters it exposes; the owner "
                       "report carries per-task latency and the receipt"})
    write_report(Path(args.out) / "member-report.json", report)
    return report


# --------------------------------------------------------------------------- roles
def _parse_endpoint(value: str) -> tuple[str, int]:
    text = str(value or "").strip()
    if text.startswith("["):
        host, _, port = text.partition("]:")
    else:
        host, _, port = text.rpartition(":")
    try:
        number = int(port)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("use HOST:PORT") from exc
    if not host or not 0 < number < 65536:
        raise argparse.ArgumentTypeError("use HOST:PORT")
    return host, number


def _relay_from_args(args: argparse.Namespace) -> RelayAddress:
    if not args.relay or not args.pin:
        raise OffLanError("--relay HOST:PORT and --pin SHA-256 are required")
    host, port = _parse_endpoint(args.relay)
    return relay_address({"host": host, "port": port, "tls_cert_sha256": args.pin})


async def run_owner(args: argparse.Namespace) -> dict[str, Any]:
    if args.app_url:
        return await _app_owner(args)
    address = _relay_from_args(args)
    if not args.enrolment_code:
        raise OffLanError("--enrolment-code is required to bootstrap a new circle")
    owner, member = make_identity(), make_identity()
    circle_id = "offlan-" + os.urandom(4).hex()
    relay_block = {"host": address.host, "port": address.port,
                   "tls_cert_sha256": address.tls_fingerprint}
    payload = {
        "circle_id": circle_id, "name": TEST_CIRCLE_NAME, "version": 1,
        "owner": owner.node_id, "members": [owner.node_id, member.node_id],
        "expires_at": (dt.datetime.now(dt.timezone.utc)
                       + dt.timedelta(days=1)).isoformat(),
        "relay": relay_block,
    }
    from relay.protocol import canonical_bytes as _canon

    document = {"manifest": payload,
                "sig": b64url(owner.sign(_canon(payload)))}
    client = RelayClient(address, circle_id, owner.node_id, owner.sign,
                         timeout=10.0, pair_timeout=args.timeout,
                         enrolment_code=args.enrolment_code,
                         bootstrap_manifest=document)
    recording: dict[str, Any] = {"tmp": Path(args.out)}
    try:
        started = time.monotonic()
        await client.connect()
        registration_ms = (time.monotonic() - started) * 1000.0
        invitation = encode_invitation({
            "type": "swarmbly-offlan", "v": 1, "mode": "relay",
            "circle_id": circle_id, "circle_name": TEST_CIRCLE_NAME,
            "member_name": TEST_MEMBER_NAME, "owner": owner.node_id,
            "member": member.node_id, "member_key": _pem_private(member),
            "relay": relay_block, "manifest": document,
        })
        print(INVITE_PREFIX + invitation)
        print(f"circle={circle_id[:12]} relay={address.host}:{address.port} "
              f"pin={address.tls_fingerprint[:16]}…")
        worker = asyncio.create_task(_owner_worker(
            client, tasks=args.tasks, recording=recording))
        await asyncio.wait_for(worker, timeout=args.timeout + 30)
        nonmember = await _nonmember_refused(address, circle_id) if args.third else None
        report = report_payload(
            role="owner", mode="relay", circle_id=circle_id,
            circle_name=TEST_CIRCLE_NAME, member_name=TEST_MEMBER_NAME,
            owner_id=owner.node_id, member_id=member.node_id, relay=address,
            handshake_ms=recording.get("handshake_ms", 0.0),
            registration_ms=registration_ms, latencies=[],
            sent=recording.get("sent", 0), received=recording.get("received", 0),
            nonmember_refused=nonmember, tasks=args.tasks,
            extra={"tls_version": recording.get("tls_version", "")})
        write_report(Path(args.out) / "owner-report.json", report)
        return report
    finally:
        await client.close()


async def run_member(args: argparse.Namespace) -> dict[str, Any]:
    if args.app_url:
        return await _app_member(args)
    decoded = decode_invitation(args.invite)
    address = relay_address(decoded["relay"])
    identity = _load_private(decoded.get("member_key") or "")
    if identity.node_id != decoded.get("member"):
        raise OffLanError("the invitation's test member key does not match")
    if parse_manifest(decoded["manifest"]).owner_node_id != decoded.get("owner"):
        raise OffLanError("the invitation's manifest names another owner")
    client = RelayClient(address, str(decoded["circle_id"]), identity.node_id,
                         identity.sign, timeout=10.0, pair_timeout=args.timeout)
    recording: dict[str, Any] = {"tmp": Path(args.out)}
    try:
        started = time.monotonic()
        await client.connect()
        registration_ms = (time.monotonic() - started) * 1000.0
        await asyncio.wait_for(
            _member_tasks(client, owner_id=str(decoded["owner"]),
                          tasks=args.tasks, recording=recording),
            timeout=args.timeout + 30)
        nonmember = await _nonmember_refused(address, str(decoded["circle_id"])) \
            if args.third else None
        report = report_payload(
            role="member", mode="relay", circle_id=str(decoded["circle_id"]),
            circle_name=str(decoded.get("circle_name") or TEST_CIRCLE_NAME),
            member_name=str(decoded.get("member_name") or TEST_MEMBER_NAME),
            owner_id=str(decoded["owner"]), member_id=identity.node_id,
            relay=address, handshake_ms=recording.get("handshake_ms", 0.0),
            registration_ms=registration_ms,
            latencies=recording.get("latencies", []),
            sent=recording.get("sent", 0), received=recording.get("received", 0),
            nonmember_refused=nonmember, tasks=args.tasks,
            extra={"tls_version": recording.get("tls_version", "")})
        write_report(Path(args.out) / "member-report.json", report)
        return report
    finally:
        await client.close()


# --------------------------------------------------------------------------- CLI
def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_offlan.py",
        description="Off-LAN relay test (content-free reports)")
    parser.add_argument("--role", choices=("owner", "member"),
                        help="owner creates and invites; member joins")
    parser.add_argument("--invite", default="", help="SWARMBLY-OFFLAN-INVITE code")
    parser.add_argument("--loopback", action="store_true",
                        help="run owner, member and a local relay on one machine")
    parser.add_argument("--out", default="offlan-report",
                        help="directory for the JSON/Markdown reports")
    parser.add_argument("--tasks", type=int, default=TEST_TASKS)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--third", action="store_true", default=True,
                        help="also verify that a non-member is refused")
    parser.add_argument("--no-third", dest="third", action="store_false")
    parser.add_argument("--keep", action="store_true",
                        help="keep the loopback temporary directory")
    parser.add_argument("--relay", default="", metavar="HOST:PORT")
    parser.add_argument("--pin", default="", help="relay certificate SHA-256")
    parser.add_argument("--enrolment-code", default="",
                        help="operator code that bootstraps the circle")
    parser.add_argument("--app-url", default="",
                        help="App local API base URL (owner or member computer)")
    parser.add_argument("--app-token", default="")
    parser.add_argument("--app-data-dir", default="",
                        help="owner App data directory (for the bootstrap key "
                             "and the signed manifest spool)")
    parser.add_argument("--endpoint", action="append", default=[],
                        help="direct HOST:PORT to advertise in the invitation")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    out = Path(args.out)
    try:
        if args.loopback:
            asyncio.run(run_loopback(out=out, tasks=args.tasks,
                                     third=args.third, keep=args.keep))
        elif args.role == "owner":
            asyncio.run(run_owner(args))
        elif args.role == "member":
            if not args.invite:
                raise OffLanError("--role member needs --invite <code>")
            asyncio.run(run_member(args))
        else:
            raise OffLanError("choose --loopback or --role owner/member")
    except (OffLanError, RelayRefused, OSError, ValueError,
            asyncio.TimeoutError) as exc:
        print(f"offlan: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
