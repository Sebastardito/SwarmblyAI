"""«Connect with someone» (0.10): a short code at the relay and one Accept."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from swarmbly_app.p2p import pairing
from swarmbly_app.p2p.pairing import (PairingError, derive, fingerprint, label,
                                      new_code, normalise_code, pair_link,
                                      parse_pair_input, safety_number, seal,
                                      unseal)

from test_relay import (RELAY_AVAILABLE, relay, relay_required,  # noqa: F401
                        make_node, nodes, send_task, wait_for)

RELAY = {"host": "relay.example.net", "port": 8765,
         "tls_cert_sha256": "ab" * 32}


class TestCodes:
    def test_new_codes_are_short_unambiguous_and_normalise(self):
        code = new_code()
        assert len(code) == 9 and code[4] == "-"
        assert not set(code.replace("-", "")) & set("ILOU")
        assert normalise_code(code.lower().replace("-", " ")) == code
        # Read aloud: O and I are taken as 0 and 1.
        assert normalise_code("7kq4-m2xo") == "7KQ4-M2X0"

    @pytest.mark.parametrize("bad", ["", "7KQ4", "7KQ4-M2XD-9", "7KQ4*M2XD"])
    def test_malformed_codes_are_refused(self, bad):
        with pytest.raises(PairingError):
            normalise_code(bad)

    def test_the_slot_and_key_are_stable_and_differ_per_code(self):
        slot, key = derive("7KQ4-M2XD")
        assert derive("7kq4m2xd") == (slot, key)
        assert len(slot) == 64 and len(key) == 32
        assert key.hex() != slot
        other_slot, other_key = derive("7KQ4-M2XE")
        assert other_slot != slot and other_key != key

    def test_messages_are_authenticated_with_the_code_key(self):
        _, key = derive("7KQ4-M2XD")
        _, wrong = derive("7KQ4-M2XE")
        sealed = seal(key, {"kind": "hello", "n": 1})
        assert unseal(key, sealed) == {"kind": "hello", "n": 1}
        with pytest.raises(PairingError):
            unseal(wrong, sealed)
        tampered = dict(sealed, n=2)
        with pytest.raises(PairingError):
            unseal(key, tampered)

    def test_labels_and_safety_numbers(self):
        node_a, node_b = "A" * 43, "B" * 43
        assert len(fingerprint(node_a)) == 4
        assert fingerprint(node_a) == fingerprint(node_a)
        assert fingerprint(node_a) != fingerprint(node_b)
        assert label("Seb", node_a) == f"Seb · {fingerprint(node_a)}"
        _, key = derive("7KQ4-M2XD")
        number = safety_number(key, node_a, node_b)
        assert number == safety_number(key, node_b, node_a)
        assert len(number) == 7 and number[3] == " "

    def test_the_pairing_line_carries_the_relay(self):
        line = pair_link("7kq4m2xd", RELAY)
        assert line == ("swarmbly-pair:7KQ4-M2XD@relay.example.net:8765"
                        f"#sha256={'ab' * 32}")
        assert parse_pair_input(line) == ("7KQ4-M2XD", RELAY)
        assert parse_pair_input(" 7kq4 m2xd ") == ("7KQ4-M2XD", None)


class TestWithoutARelay:
    def test_hosting_needs_a_relay_and_says_so(self, nodes):
        host, _ = nodes("Seb")
        assert host.pairing.status()["relay_ready"] is False
        with pytest.raises(PairingError) as exc:
            host.pairing.start_host()
        assert exc.value.code == pairing.E_PAIR_RELAY

    def test_a_bare_code_needs_a_relay_on_the_guest(self, nodes):
        guest, _ = nodes("Ana")
        with pytest.raises(PairingError) as exc:
            guest.pairing.start_guest("7KQ4-M2XD")
        assert exc.value.code == pairing.E_PAIR_RELAY

    def test_the_default_relay_setting_round_trips(self, nodes):
        host, _ = nodes("Seb")
        saved = host.circles.set_default_relay(
            f"relay://relay.example.net:8765#sha256={'ab' * 32}")
        assert saved == RELAY
        assert host.circles.default_relay() == RELAY
        assert host.pairing.status()["relay"] == RELAY
        host.circles.set_default_relay(None)
        assert host.circles.default_relay() is None


def _open_relay(relay, tmp_path):  # noqa: F811
    return relay(tmp_path / "relay-circles",
                 statefile=tmp_path / "relay-state" / "operator-state.json",
                 open_circles=5)


def _relay_dict(harness) -> dict:
    address = harness.address
    return {"host": address["host"], "port": address["port"],
            "tls_cert_sha256": address["pin"]}


def _session(state) -> dict:
    return state.pairing.status()["session"] or {}


@relay_required
class TestPairingEndToEnd:
    def test_two_strangers_connect_with_a_code_and_one_accept(
            self, nodes, relay, tmp_path, monkeypatch):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb", worker=True)
        guest, _ = nodes("Ana")
        host.circles.set_default_relay(_relay_dict(harness))
        started = host.pairing.start_host()
        code = started["session"]["code"]
        line = started["session"]["link"]
        assert code and line.startswith("swarmbly-pair:")
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)

        # The guest has no relay yet: the pairing line brings it.
        guest.pairing.start_guest(line)
        assert wait_for(lambda: _session(host).get("status") == "asking", 15)
        asking = _session(host)
        assert asking["peer"]["node_id"] == guest.identity.node_id
        assert asking["peer"]["label"].startswith("Ana · ")
        assert wait_for(lambda: _session(guest).get("safety"), 10)
        assert _session(guest)["safety"] == asking["safety"]
        assert _session(guest)["peer"]["label"].startswith("Seb · ")
        assert guest.circles.default_relay() == _relay_dict(harness)

        host.pairing.answer(True)
        assert wait_for(lambda: _session(guest).get("status") == "connected", 30)
        assert wait_for(lambda: _session(host).get("status") == "connected", 10)
        circle_id = _session(host)["circle_id"]
        assert _session(guest)["circle_id"] == circle_id
        manifest = guest.circles.manifests[circle_id]
        assert manifest["owner"] == host.identity.node_id
        assert {m["node_id"] for m in manifest["members"]} == {
            host.identity.node_id, guest.identity.node_id}
        # The relay serves the open circle without any operator code.
        held = harness.server.store.get(circle_id)
        assert held is not None and held.contains(guest.identity.node_id)
        # The code was never written anywhere on either computer's bus.
        events = [e for e in host.bus._history if e["type"] == "pair.updated"]
        assert events and all(code not in str(e) for e in events)

        # And the guest can now ask the host's computer through the relay
        # alone (no direct path, as between two homes).
        assert wait_for(lambda: host.nodes.relay_status(circle_id)["status"]
                        == "connected", 30)
        assert wait_for(lambda: guest.nodes.relay_status(circle_id)["status"]
                        == "connected", 30)

        async def no_direct(*args, **kwargs):
            return None

        monkeypatch.setattr(guest.nodes, "_connect", no_direct)
        guest.nodes.drop_peer(host.identity.node_id, "test: no direct path")
        host.nodes.drop_peer(guest.identity.node_id, "test: no direct path")
        final = send_task(guest)
        assert final["meta"]["status"] == "done", final["meta"]
        assert final["meta"]["executed"] == "distributed", final["meta"]
        assert guest.nodes.peers[host.identity.node_id].transport == "relayed"

    def test_the_host_can_decline(self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        guest, _ = nodes("Ana")
        host.circles.set_default_relay(_relay_dict(harness))
        guest.circles.set_default_relay(_relay_dict(harness))
        code = host.pairing.start_host()["session"]["code"]
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)
        guest.pairing.start_guest(code)          # a bare code: default relay
        assert wait_for(lambda: _session(host).get("status") == "asking", 15)
        host.pairing.answer(False)
        assert wait_for(lambda: _session(guest).get("status") == "declined", 15)
        assert _session(host)["status"] == "declined"
        assert not guest.circles.list_payload()["circles"]
        assert harness.server.store.all() == []

    def test_a_wrong_code_is_reported_and_nothing_changes(
            self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        guest, _ = nodes("Ana")
        guest.circles.set_default_relay(_relay_dict(harness))
        guest.pairing.start_guest("ZZZZ-ZZZZ")
        assert wait_for(lambda: _session(guest).get("status") == "error", 15)
        assert pairing.E_PAIR_CODE in _session(guest)["error"]
        assert "no_such_code" in _session(guest)["error"]

    def test_one_pairing_at_a_time_and_cancel(self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        host.circles.set_default_relay(_relay_dict(harness))
        host.pairing.start_host()
        with pytest.raises(PairingError) as exc:
            host.pairing.start_host()
        assert exc.value.code == pairing.E_PAIR_BUSY
        host.pairing.cancel()
        assert wait_for(lambda: _session(host).get("status") == "cancelled", 10)
        host.pairing.start_host()   # a new code once the old one is gone
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)
        host.pairing.cancel()
        host.pairing.wait(5)

    def test_the_api_drives_the_whole_flow(self, nodes, relay, tmp_path):  # noqa: F811
        from fastapi.testclient import TestClient

        from swarmbly_app.api import create_app

        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        guest, _ = nodes("Ana")
        clients = []
        for state in (host, guest):
            app = create_app(state)
            client = TestClient(app, base_url="http://127.0.0.1:8765")
            client.headers["X-Swarmbly-Token"] = app.state.guard.token
            clients.append(client)
        api_host, api_guest = clients
        reply = api_host.post("/api/pair/profile", json={
            "name": "Sebastián",
            "relay": "{host}:{port}#sha256={pin}".format(**harness.address)})
        assert reply.status_code == 200, reply.text
        assert reply.json()["me"]["label"].startswith("Sebastián · ")
        assert reply.json()["me"]["name_set"] is True
        line = api_host.post("/api/pair/host").json()["session"]["link"]
        assert wait_for(lambda: api_host.get("/api/pair").json()["session"]
                        ["status"] == "waiting", 10)
        assert api_guest.post("/api/pair/join", json={"code": line}).status_code == 200
        assert wait_for(lambda: api_host.get("/api/pair").json()["session"]
                        ["status"] == "asking", 15)
        assert api_host.post("/api/pair/answer",
                             json={"accept": True}).status_code == 200
        assert wait_for(lambda: api_guest.get("/api/pair").json()["session"]
                        ["status"] == "connected", 30)
        listed = api_guest.get("/api/circles").json()["circles"][0]
        assert {m["label"].split(" · ")[0] for m in listed["members"]} == {
            "Sebastián", "Ana"}
        # Nothing to answer any more.
        assert api_host.post("/api/pair/answer",
                             json={"accept": True}).status_code == 409


class TestEdgeCases:
    def test_an_old_relay_is_named_as_such(self):
        error = pairing._relay_refusal({"type": "error",
                                        "code": "expected_register"})
        assert error.code == pairing.E_PAIR_RELAY
        assert "relay_too_old" in error.detail

    def test_the_paired_circle_holds_five_then_a_new_one_starts(self, nodes):
        from swarmbly_app.identity import b64url

        host, _ = nodes("Seb")
        fakes = [b64url(bytes([n]) * 32) for n in range(1, 6)]
        first = None
        for index, node_id in enumerate(fakes[:4]):
            manifest = host.circles.pair_add_member(RELAY, node_id, f"P{index}")
            first = first or manifest["circle_id"]
            assert manifest["circle_id"] == first
        assert len(host.circles.manifests[first]["members"]) == 5
        # Pairing the same person again changes nothing but the version.
        again = host.circles.pair_add_member(RELAY, fakes[0], "P0")
        assert again["circle_id"] == first
        assert len(again["members"]) == 5
        extra = host.circles.pair_add_member(RELAY, fakes[4], "P4")
        assert extra["circle_id"] != first
        assert {m["node_id"] for m in extra["members"]} == {
            host.identity.node_id, fakes[4]}
        assert extra["relay"]["host"] == RELAY["host"]


@relay_required
class TestPairingEndToEndMore:
    def test_they_connect_right_after_pairing_and_the_owner_can_test(
            self, nodes, relay, tmp_path, monkeypatch):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb", worker=True)
        guest, _ = nodes("Ana", worker=True)

        async def no_direct(*args, **kwargs):
            return None

        # Two homes: neither can reach the other directly.
        monkeypatch.setattr(guest.nodes, "_connect", no_direct)
        monkeypatch.setattr(host.nodes, "_connect", no_direct)
        host.circles.set_default_relay(_relay_dict(harness))
        line = host.pairing.start_host()["session"]["link"]
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)
        guest.pairing.start_guest(line)
        assert wait_for(lambda: _session(host).get("status") == "asking", 15)
        # Before anyone has tried, the panel says «not tried», not «unreachable».
        host.pairing.answer(True)
        assert wait_for(lambda: _session(guest).get("status") == "connected", 30)
        circle_id = _session(guest)["circle_id"]
        # No question asked: the connection opens by itself, through the relay.
        assert wait_for(lambda: (_session(guest).get("link_state") or {})
                        .get("transport") == "relayed", 60), _session(guest)
        assert wait_for(lambda: (_session(host).get("link_state") or {})
                        .get("transport") == "relayed", 60), _session(host)

        def row(state, node_id):
            for circle in state.circles.connectivity_payload()["circles"]:
                if circle["circle_id"] == circle_id:
                    return next(m for m in circle["members"]
                                if m["node_id"] == node_id)

        assert row(host, guest.identity.node_id)["reachability"] == "relay"
        assert row(guest, host.identity.node_id)["reachability"] == "relay"
        # The owner tests the member (until 0.10.0b1 only members could).
        result = host.circles.probe(circle_id, guest.identity.node_id)
        assert result["ok"] is True, result
        assert result["target"] == guest.identity.node_id
        assert result["transport"] == "relayed"
        # And the member still tests the owner.
        assert guest.circles.probe(circle_id)["ok"] is True

    def test_a_code_works_for_one_guest_only(self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        first, _ = nodes("Ana")
        second, _ = nodes("Eve")
        host.circles.set_default_relay(_relay_dict(harness))
        line = host.pairing.start_host()["session"]["link"]
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)
        first.pairing.start_guest(line)
        assert wait_for(lambda: _session(host).get("status") == "asking", 15)
        second.pairing.start_guest(line)
        assert wait_for(lambda: _session(second).get("status") == "error", 15)
        assert "no_such_code" in _session(second)["error"]
        # The first request is still the one waiting for an answer.
        assert _session(host)["peer"]["node_id"] == first.identity.node_id
        host.pairing.answer(False)
        assert wait_for(lambda: _session(first).get("status") == "declined", 15)

    def test_an_unused_code_expires_and_is_then_refused(
            self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        guest, _ = nodes("Ana")
        host.circles.set_default_relay(_relay_dict(harness))
        host.pairing.ttl_s = 2
        line = host.pairing.start_host()["session"]["link"]
        assert wait_for(lambda: _session(host).get("status") == "expired", 15)
        guest.pairing.start_guest(line)
        assert wait_for(lambda: _session(guest).get("status") == "error", 15)
        assert "no_such_code" in _session(guest)["error"]

    def test_the_guest_cancels_while_waiting(self, nodes, relay, tmp_path):  # noqa: F811
        harness = _open_relay(relay, tmp_path)
        host, _ = nodes("Seb")
        guest, _ = nodes("Ana")
        host.circles.set_default_relay(_relay_dict(harness))
        line = host.pairing.start_host()["session"]["link"]
        assert wait_for(lambda: _session(host).get("status") == "waiting", 10)
        guest.pairing.start_guest(line)
        assert wait_for(lambda: _session(host).get("status") == "asking", 15)
        guest.pairing.cancel()
        assert wait_for(lambda: _session(guest).get("status") == "cancelled", 10)
        assert wait_for(lambda: _session(host).get("status") == "cancelled", 15)
        assert not host.circles.list_payload()["circles"] or all(
            guest.identity.node_id not in {m["node_id"] for m in c["members"]}
            for c in host.circles.list_payload()["circles"])
