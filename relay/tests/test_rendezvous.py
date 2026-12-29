# SPDX-License-Identifier: AGPL-3.0-only
"""Protocol v3: the pairing rendezvous and open small circles."""

from __future__ import annotations

import asyncio
import hashlib
import json

import pytest

from relay.client import RelayClient, RelayRefused
from relay.protocol import read_frame, write_frame
from relay.tests.support import (close_writer, make_identity, manifest_payload,
                                 raw_connection, sign_manifest,
                                 start_empty_relay)

SLOT = hashlib.sha256(b"test slot").hexdigest()


async def _open(address, role: str, slot: str = SLOT):
    reader, writer = await raw_connection(address)
    await write_frame(writer, {"type": "rendezvous", "v": 3, "slot": slot,
                               "role": role})
    reply = await read_frame(reader, timeout=5.0)
    return reader, writer, reply


def test_host_and_guest_exchange_messages_and_the_slot_is_single_use(tmp_path):
    async def run():
        server, address, _ = await start_empty_relay(tmp_path)
        try:
            h_reader, h_writer, opened = await _open(address, "host")
            assert opened["type"] == "rendezvous_open"
            assert opened["expires_in"] == 900
            g_reader, g_writer, joined = await _open(address, "guest")
            assert joined["type"] == "rendezvous_joined"
            assert (await read_frame(h_reader, timeout=5.0))["type"] == "rendezvous_guest"
            await write_frame(g_writer, {"type": "rendezvous_msg",
                                         "body": {"kind": "hello", "n": 1}})
            got = await read_frame(h_reader, timeout=5.0)
            assert got == {"type": "rendezvous_msg", "body": {"kind": "hello", "n": 1}}
            await write_frame(h_writer, {"type": "rendezvous_msg",
                                         "body": {"kind": "welcome"}})
            got = await read_frame(g_reader, timeout=5.0)
            assert got["body"] == {"kind": "welcome"}
            assert server.status_payload()["pairing_codes_open"] == 1
            # A second guest with the same code is refused: one use only.
            r2, w2, refused = await _open(address, "guest")
            assert refused["type"] == "error" and refused["code"] == "no_such_code"
            await close_writer(w2)
            await write_frame(h_writer, {"type": "close"})
            closed = await read_frame(g_reader, timeout=5.0)
            assert closed["type"] == "rendezvous_closed"
            await close_writer(h_writer)
            await close_writer(g_writer)
            await asyncio.sleep(0.05)
            assert server.status_payload()["pairing_codes_open"] == 0
            # Nothing was written to disk for the rendezvous.
            assert not list((tmp_path / "circles-empty").glob("*.json"))
        finally:
            await server.stop()

    asyncio.run(run())


def test_wrong_codes_are_rate_limited_per_source(tmp_path):
    async def run():
        server, address, _ = await start_empty_relay(tmp_path, max_code_failures=3)
        try:
            for index in range(3):
                slot = hashlib.sha256(f"wrong {index}".encode()).hexdigest()
                _, writer, reply = await _open(address, "guest", slot)
                assert reply["code"] == "no_such_code"
                await close_writer(writer)
            _, writer, reply = await _open(address, "guest")
            assert reply["code"] == "code_rate_limited"
            await close_writer(writer)
        finally:
            await server.stop()

    asyncio.run(run())


def test_bad_slots_roles_and_duplicate_hosts_are_refused(tmp_path):
    async def run():
        server, address, _ = await start_empty_relay(tmp_path)
        try:
            _, w1, reply = await _open(address, "host", "not-hex")
            assert reply["code"] == "invalid_slot"
            _, w2, reply = await _open(address, "spectator")
            assert reply["code"] == "invalid_role"
            _, w3, reply = await _open(address, "host")
            assert reply["type"] == "rendezvous_open"
            _, w4, reply = await _open(address, "host")
            assert reply["code"] == "slot_taken"
            for writer in (w1, w2, w3, w4):
                await close_writer(writer)
        finally:
            await server.stop()

    asyncio.run(run())


def test_an_unused_code_expires(tmp_path):
    async def run():
        server, address, _ = await start_empty_relay(tmp_path)
        server.rendezvous.ttl = 0.3
        try:
            reader, writer, reply = await _open(address, "host")
            assert reply["type"] == "rendezvous_open"
            expired = await read_frame(reader, timeout=5.0)
            assert expired["type"] == "error" and expired["code"] == "expired"
            await close_writer(writer)
            _, w2, reply = await _open(address, "guest")
            assert reply["code"] == "no_such_code"
            await close_writer(w2)
        finally:
            await server.stop()

    asyncio.run(run())


def test_oversize_messages_are_refused(tmp_path):
    async def run():
        server, address, _ = await start_empty_relay(tmp_path)
        try:
            h_reader, h_writer, _ = await _open(address, "host")
            g_reader, g_writer, _ = await _open(address, "guest")
            await read_frame(h_reader, timeout=5.0)
            await write_frame(g_writer, {"type": "rendezvous_msg",
                                         "body": {"x": "a" * 17000}})
            reply = await read_frame(g_reader, timeout=5.0)
            assert reply["code"] == "bad_message"
            closed = await read_frame(h_reader, timeout=5.0)
            assert closed["type"] == "rendezvous_closed"
            await close_writer(h_writer)
            await close_writer(g_writer)
        finally:
            await server.stop()

    asyncio.run(run())


# -- open small circles --------------------------------------------------------
def _document(owner, members, *, circle_id: str, version: int = 1):
    return sign_manifest(manifest_payload(owner, members, circle_id=circle_id,
                                          version=version), owner)


def test_open_circles_are_off_by_default(tmp_path):
    async def run():
        owner = make_identity()
        server, address, _ = await start_empty_relay(tmp_path)
        client = RelayClient(address, "circle-open", owner.node_id, owner.sign,
                             timeout=5.0,
                             bootstrap_manifest=_document(owner, [owner],
                                                          circle_id="circle-open"))
        try:
            with pytest.raises(RelayRefused) as exc:
                await client.connect()
            assert exc.value.code == "unknown_circle"
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_a_small_circle_starts_without_a_code_and_stays_capped(tmp_path):
    async def run():
        owner, a, b, c = (make_identity() for _ in range(4))
        server, address, _ = await start_empty_relay(tmp_path, open_circles=3)
        circle = "circle-open"
        client = RelayClient(address, circle, owner.node_id, owner.sign,
                             timeout=5.0,
                             bootstrap_manifest=_document(owner, [owner, a],
                                                          circle_id=circle))
        try:
            await client.connect()
            assert client.bootstrap_ack is not None
            assert client.bootstrap_ack["member_count"] == 2
            assert server.store.get(circle).contains(a.node_id)
            saved = json.loads((tmp_path / "state" / "open-circles.json")
                               .read_text(encoding="utf-8"))
            assert saved["circles"][circle]["max_members"] == 3
            assert owner.node_id not in json.dumps(saved)
            ack = await client.push_manifest(
                _document(owner, [owner, a, b], circle_id=circle, version=2))
            assert ack["version"] == 2
            with pytest.raises(RelayRefused) as exc:
                await client.push_manifest(
                    _document(owner, [owner, a, b, c], circle_id=circle, version=3))
            assert exc.value.code == "too_many_members"
            status = server.status_payload()["open_circles"]
            assert status == {"enabled": True, "max_members": 3, "served": 1}
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_open_bootstrap_refuses_large_or_foreign_manifests(tmp_path):
    async def run():
        owner, other, a, b = (make_identity() for _ in range(4))
        server, address, _ = await start_empty_relay(tmp_path, open_circles=2)
        try:
            too_big = RelayClient(
                address, "circle-big", owner.node_id, owner.sign, timeout=5.0,
                bootstrap_manifest=_document(owner, [owner, a, b],
                                             circle_id="circle-big"))
            with pytest.raises(RelayRefused) as exc:
                await too_big.connect()
            assert exc.value.code == "too_many_members"
            await too_big.close()
            foreign = RelayClient(
                address, "circle-x", owner.node_id, owner.sign, timeout=5.0,
                bootstrap_manifest=_document(other, [other, owner],
                                             circle_id="circle-x"))
            with pytest.raises(RelayRefused) as exc:
                await foreign.connect()
            assert exc.value.code == "owner_mismatch"
            await foreign.close()
            assert server.store.get("circle-big") is None
            assert server.store.get("circle-x") is None
        finally:
            await server.stop()

    asyncio.run(run())


def test_an_open_registration_without_a_manifest_is_closed(tmp_path):
    async def run():
        owner = make_identity()
        server, address, _ = await start_empty_relay(tmp_path, open_circles=2,
                                                     register_timeout=0.5)
        client = RelayClient(address, "circle-idle", owner.node_id, owner.sign,
                             timeout=5.0)
        try:
            await client.connect()
            assert client.bootstrap_required
            # It is not registered as a reachable acceptor meanwhile.
            assert not server._by_node.get(("circle-idle", owner.node_id))
            reply = await read_frame(client.reader, timeout=5.0)
            assert reply.get("type") == "error"
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_open_circles_per_source_limit(tmp_path):
    async def run():
        owner = make_identity()
        server, address, _ = await start_empty_relay(tmp_path, open_circles=2,
                                                     open_circles_per_source_per_day=1)
        try:
            first = RelayClient(address, "circle-one", owner.node_id, owner.sign,
                                timeout=5.0,
                                bootstrap_manifest=_document(owner, [owner],
                                                             circle_id="circle-one"))
            await first.connect()
            await first.close()
            second = RelayClient(address, "circle-two", owner.node_id, owner.sign,
                                 timeout=5.0,
                                 bootstrap_manifest=_document(owner, [owner],
                                                              circle_id="circle-two"))
            with pytest.raises(RelayRefused) as exc:
                await second.connect()
            assert exc.value.code == "open_limit"
            await second.close()
        finally:
            await server.stop()

    asyncio.run(run())


def test_an_operator_code_still_works_when_open_circles_are_on(tmp_path):
    async def run():
        owner, a, b, c = (make_identity() for _ in range(4))
        server, address, state = await start_empty_relay(tmp_path, open_circles=2)
        code, _ = state.issue(label="Big", ttl="1h", max_members=10)
        client = RelayClient(address, "circle-big", owner.node_id, owner.sign,
                             timeout=5.0, enrolment_code=code,
                             bootstrap_manifest=_document(owner, [owner, a, b, c],
                                                          circle_id="circle-big"))
        try:
            await client.connect()
            assert client.bootstrap_ack["member_count"] == 4
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())
