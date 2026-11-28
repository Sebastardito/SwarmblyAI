# SPDX-License-Identifier: AGPL-3.0-only
"""Operator enrolment bootstrap over the normal signed registration."""

from __future__ import annotations

import asyncio
import json

import pytest

from relay.client import RelayAddress, RelayClient, RelayRefused
from relay.manifest import parse_manifest
from relay.tests.support import (make_identity, manifest_payload, sign_manifest,
                                 start_empty_relay)

CIRCLE = "circle-bootstrap"


def _client(address: RelayAddress, identity, *, code: str = "",
            manifest: dict | None = None) -> RelayClient:
    return RelayClient(address, CIRCLE, identity.node_id, identity.sign,
                       timeout=5.0, pair_timeout=5.0,
                       enrolment_code=code, bootstrap_manifest=manifest)


def _document(owner, members, *, version: int = 1, circle_id: str = CIRCLE):
    return sign_manifest(
        manifest_payload(owner, members, circle_id=circle_id, version=version),
        owner)


def test_valid_code_bootstraps_the_first_manifest(tmp_path):
    async def run():
        owner, member = make_identity(), make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        code, record = state.issue(label="Beta", ttl="72h", max_members=10)
        document = _document(owner, [owner, member])
        client = _client(address, owner, code=code, manifest=document)
        try:
            await client.connect()
            assert client.bootstrap_ack is not None
            assert client.bootstrap_ack["type"] == "bootstrap_ack"
            assert client.bootstrap_ack["version"] == 1
            assert client.bootstrap_ack["member_count"] == 2
            held = server.store.get(CIRCLE)
            assert held is not None and held.contains(member.node_id)
            on_disk = next((tmp_path / "circles-empty").glob("*.json"))
            parsed = parse_manifest(json.loads(on_disk.read_text(encoding="utf-8")))
            assert parsed.owner_node_id == owner.node_id
            # The code is now used, and the file stores only a hash.
            used = state.get(record.id)
            assert used is not None and used.status() == "used"
            raw = state.path.read_text(encoding="utf-8")
            assert code not in raw
            # A fresh registration for the now-served circle needs no code.
            member_client = _client(address, member)
            await member_client.connect()
            await member_client.close()
            # The owner can push the next version immediately.
            ack = await client.push_manifest(_document(owner, [owner], version=2))
            assert ack["version"] == 2
            # The code is used: it cannot bootstrap a second circle.
            other_circle = RelayClient(
                address, "circle-other", owner.node_id, owner.sign,
                timeout=5.0, enrolment_code=code)
            with pytest.raises(RelayRefused) as exc:
                await other_circle.connect()
            assert exc.value.code == "bad_enrolment_code"
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_without_a_valid_code_nothing_is_created(tmp_path):
    async def run():
        owner = make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        try:
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner).connect()
            assert exc.value.code == "unknown_circle"
            # With no state file at all, even a bogus code keeps the old
            # compatible refusal instead of advertising the bootstrap surface.
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner, code="swe1_dead_beef").connect()
            assert exc.value.code == "unknown_circle"
            code, _ = state.issue(label="Later")
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner).connect()
            assert exc.value.code == "enrolment_required"
            assert server.store.all() == []
            assert state.find(code) is not None and state.find(code).active()
            # There is no manifest file on disk either.
            assert list((tmp_path / "circles-empty").glob("*.json")) == []
        finally:
            await server.stop()

    asyncio.run(run())


def test_bad_manifest_is_refused_and_the_code_stays_usable(tmp_path):
    async def run():
        owner, other = make_identity(), make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        code, record = state.issue(label="Retry")
        client = _client(address, owner, code=code)
        try:
            await client.connect()
            # Signed by another key but naming the registered owner: the
            # signature check fails before any authority check.
            forged = sign_manifest(manifest_payload(owner, [owner], circle_id=CIRCLE), other)
            with pytest.raises(RelayRefused) as exc:
                await client.bootstrap(forged)
            assert exc.value.code == "bad_signature"
            assert state.get(record.id).status() == "unused"
            assert server.store.all() == []
            # The same registered connection can retry with a good document.
            ack = await client.bootstrap(_document(owner, [owner]))
            assert ack["version"] == 1
            assert state.get(record.id).status() == "used"
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_manifest_owner_must_be_the_registered_node(tmp_path):
    async def run():
        owner, other = make_identity(), make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        code, record = state.issue(label="Owner check")
        client = _client(address, owner, code=code)
        try:
            await client.connect()
            wrong_owner = _document(other, [owner, other])
            with pytest.raises(RelayRefused) as exc:
                await client.bootstrap(wrong_owner)
            assert exc.value.code == "owner_mismatch"
            assert state.get(record.id).status() == "unused"
            assert server.store.all() == []
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_max_members_is_enforced(tmp_path):
    async def run():
        owner, member = make_identity(), make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        code, record = state.issue(label="Small", max_members=1)
        client = _client(address, owner, code=code)
        try:
            await client.connect()
            with pytest.raises(RelayRefused) as exc:
                await client.bootstrap(_document(owner, [owner, member]))
            assert exc.value.code == "too_many_members"
            assert state.get(record.id).status() == "unused"
            ack = await client.bootstrap(_document(owner, [owner]))
            assert ack["member_count"] == 1
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())


def test_a_second_bootstrap_cannot_replace_the_held_circle(tmp_path):
    async def run():
        owner, member = make_identity(), make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        code, _ = state.issue(label="Race")
        first = _client(address, owner, code=code)
        second = _client(address, owner, code=code)
        try:
            await first.connect()
            await second.connect()
            await first.bootstrap(_document(owner, [owner]))
            with pytest.raises(RelayRefused) as exc:
                await second.bootstrap(_document(owner, [owner, member]))
            assert exc.value.code in ("circle_exists", "code_unusable")
            assert not server.store.get(CIRCLE).contains(member.node_id)
        finally:
            await first.close()
            await second.close()
            await server.stop()

    asyncio.run(run())


def test_revoked_and_expired_codes_are_refused(tmp_path):
    async def run():
        owner = make_identity()
        server, address, state = await start_empty_relay(tmp_path)
        revoked, revoked_record = state.issue(label="Revoked")
        expired, expired_record = state.issue(label="Expired", ttl="1s")
        try:
            state.revoke(revoked_record.id)
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner, code=revoked).connect()
            assert exc.value.code == "bad_enrolment_code"
            # Rewind only the stored expiry; the hash is unchanged.
            import datetime as dt
            data = json.loads(state.path.read_text(encoding="utf-8"))
            for item in data["codes"]:
                if item["id"] == expired_record.id:
                    item["expires_at"] = (
                        dt.datetime.now(dt.timezone.utc)
                        - dt.timedelta(seconds=5)).isoformat().replace("+00:00", "Z")
            state.path.write_text(json.dumps(data), encoding="utf-8")
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner, code=expired).connect()
            assert exc.value.code == "bad_enrolment_code"
            assert server.store.all() == []
        finally:
            await server.stop()

    asyncio.run(run())


def test_failed_code_attempts_are_rate_limited_per_source(tmp_path):
    async def run():
        owner = make_identity()
        server, address, state = await start_empty_relay(
            tmp_path, max_code_failures=2, code_failure_window=3600)
        state.issue(label="Limit", ttl="1h")
        try:
            for attempt in (1, 2):
                with pytest.raises(RelayRefused) as exc:
                    await _client(address, owner, code=f"swe1_dead_{attempt}").connect()
                assert exc.value.code == "bad_enrolment_code"
            with pytest.raises(RelayRefused) as exc:
                await _client(address, owner, code="swe1_dead_third").connect()
            assert exc.value.code == "code_rate_limited"
            assert server.store.all() == []
        finally:
            await server.stop()

    asyncio.run(run())
