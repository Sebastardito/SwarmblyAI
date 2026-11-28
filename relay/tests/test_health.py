# SPDX-License-Identifier: AGPL-3.0-only
"""Loopback health/status endpoint: metadata only, no ids."""

from __future__ import annotations

import asyncio
import json
import socket
import urllib.request

from relay.status import fetch
from relay.tests.support import (make_identity, manifest_payload,
                                 sign_manifest, start_empty_relay)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _get(port: int, path: str) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
        return json.loads(response.read().decode("utf-8"))


def test_health_and_status_are_metadata_only(tmp_path):
    async def run():
        owner, member = make_identity(), make_identity()
        health_port = _free_port()
        server, address, state = await start_empty_relay(
            tmp_path, status_host="127.0.0.1", status_port=health_port)
        code, _ = state.issue(label="Status")
        document = sign_manifest(
            manifest_payload(owner, [owner, member], circle_id="circle-status"),
            owner)
        from relay.client import RelayClient
        client = RelayClient(address, "circle-status", owner.node_id, owner.sign,
                             timeout=5.0, enrolment_code=code,
                             bootstrap_manifest=document)
        try:
            await client.connect()
            health = _get(health_port, "/healthz")
            assert health["status"] == "ok"
            status = _get(health_port, "/status")
            assert status["status"] == "ok"
            assert status["circles_served"] == 1
            assert status["members_connected"] == 1
            assert status["splices_active"] == 0
            assert status["circles"][0]["circle"] == "circle-statu"
            assert owner.node_id not in json.dumps(status)
            assert member.node_id not in json.dumps(status)
            assert set(status["circles"][0]) == {"circle", "version", "members"}
            queried = fetch("127.0.0.1", health_port)
            assert queried["circles_served"] == 1
        finally:
            await client.close()
            await server.stop()

    asyncio.run(run())
