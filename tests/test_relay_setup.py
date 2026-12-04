# SPDX-License-Identifier: AGPL-3.0-only
"""Relay setup (0.9.0): one-line links and the owner-local enrolment code."""

from __future__ import annotations

import json

import pytest

from swarmbly_app.p2p.circles import (
    E_CIRCLE_ENROLMENT,
    E_CIRCLE_RELAY,
    E_CIRCLE_RELAY_PIN,
    CircleError,
    decode_invitation,
    parse_relay_link,
)
from swarmbly_app.p2p.messages import canonical_bytes
from test_api_lce import make_client

PIN = "b" * 64


def address(port: int = 8765) -> dict:
    return {"host": "relay.example.org", "port": port,
            "tls_cert_sha256": PIN}


class TestRelayLink:
    def test_pin_and_optional_code_are_read_from_the_fragment(self):
        parsed = parse_relay_link(
            f"relay://relay.example.org:8765#sha256={PIN}&code=ABC-123")
        assert parsed["relay"] == address()
        assert parsed["enrolment_code"] == "ABC-123"

    def test_link_without_a_code_is_valid(self):
        parsed = parse_relay_link(
            f"relay://relay.example.org:8765#sha256={PIN}")
        assert parsed["enrolment_code"] == ""

    def test_ipv6_and_aliases(self):
        parsed = parse_relay_link(
            f"relay://[2001:db8::1]:9443#pin={PIN}&enrolment=XY-9")
        assert parsed["relay"]["host"] == "2001:db8::1"
        assert parsed["relay"]["port"] == 9443
        assert parsed["enrolment_code"] == "XY-9"

    def test_a_link_without_a_pin_is_refused(self):
        with pytest.raises(CircleError) as exc:
            parse_relay_link("relay://relay.example.org:8765#code=ABC-123")
        assert exc.value.code == E_CIRCLE_RELAY_PIN

    def test_a_malformed_pin_is_refused(self):
        with pytest.raises(CircleError) as exc:
            parse_relay_link("relay://relay.example.org:8765#sha256=abc")
        assert exc.value.code == E_CIRCLE_RELAY_PIN

    def test_other_schemes_and_credentials_are_refused(self):
        with pytest.raises(CircleError) as exc:
            parse_relay_link(f"https://relay.example.org#sha256={PIN}")
        assert exc.value.code == E_CIRCLE_RELAY
        with pytest.raises(CircleError):
            parse_relay_link(
                f"relay://user:pass@relay.example.org:8765#sha256={PIN}")

    def test_a_code_with_whitespace_is_refused(self):
        with pytest.raises(CircleError) as exc:
            parse_relay_link(
                f"relay://relay.example.org:8765#sha256={PIN}&code=bad code")
        assert exc.value.code == E_CIRCLE_ENROLMENT


class TestOwnerLocalEnrolment:
    def test_code_is_stored_locally_but_never_signed_or_invited(self, app_state):
        circle = app_state.circles.create_circle("Taller")
        cid = circle["circle_id"]
        updated = app_state.circles.set_relay(cid, address(),
                                              enrolment_code="ABC-123")
        assert updated["relay"] == address()
        assert "enrolment" not in canonical_bytes(updated).decode("utf-8")
        assert "ABC-123" not in canonical_bytes(updated).decode("utf-8")
        assert app_state.circles.relay_enrolment_present(cid) is True

        invited = app_state.circles.invite(
            cid, endpoints=["127.0.0.1:9765"])
        invitation = decode_invitation(invited["code"])
        assert invitation["relay"] == address()
        assert "ABC-123" not in json.dumps(invitation)
        assert "code" not in invitation

        listed = app_state.circles.list_payload()
        entry = next(c for c in listed["circles"] if c["circle_id"] == cid)
        assert entry["relay_enrolment"] is True
        assert "ABC-123" not in json.dumps(listed)

    def test_removing_the_relay_also_removes_the_code(self, app_state):
        circle = app_state.circles.create_circle("Taller")
        cid = circle["circle_id"]
        app_state.circles.set_relay(cid, address(), enrolment_code="ABC-123")
        app_state.circles.set_relay(cid, None)
        assert app_state.circles.relay_enrolment_present(cid) is False
        assert app_state.circles.manifests[cid].get("relay") is None

    def test_adding_a_code_to_an_existing_relay_signs_a_new_version(self, app_state):
        circle = app_state.circles.create_circle("Taller")
        cid = circle["circle_id"]
        first = app_state.circles.set_relay(cid, address())
        assert first["version"] == 2
        second = app_state.circles.set_relay(cid, address(),
                                             enrolment_code="ABC-123")
        assert second["version"] == 3
        assert app_state.circles.relay_enrolment_present(cid) is True


class TestRelaySetupAPI:
    def test_paste_a_link_and_remove_it(self, app_state):
        client = make_client(app_state)
        circle = client.post("/api/circles", json={"name": "Taller"}).json()
        cid = circle["circle_id"]
        saved = client.post(f"/api/circles/{cid}/relay", json={
            "link": f"relay://relay.example.org:8765#sha256={PIN}&code=ABC-123"})
        assert saved.status_code == 200, saved.text
        assert saved.json()["relay"] == address()
        assert app_state.circles.relay_enrolment_present(cid) is True
        removed = client.post(f"/api/circles/{cid}/relay", json={"relay": None})
        assert removed.status_code == 200, removed.text
        assert removed.json().get("relay") is None

    def test_a_bad_link_is_a_400(self, app_state):
        client = make_client(app_state)
        circle = client.post("/api/circles", json={"name": "Taller"}).json()
        cid = circle["circle_id"]
        bad = client.post(f"/api/circles/{cid}/relay",
                          json={"link": "relay://relay.example.org:8765"})
        assert bad.status_code == 400
        assert "E_CIRCLE_RELAY_PIN" in bad.text

    def test_test_route_reports_the_probe_without_saving(self, app_state,
                                                          monkeypatch):
        client = make_client(app_state)
        circle = client.post("/api/circles", json={"name": "Taller"}).json()
        cid = circle["circle_id"]
        calls = {}

        def fake_test(circle_id, relay, *, enrolment_code=None):
            calls.update(circle_id=circle_id, relay=relay,
                         code=enrolment_code)
            return {"ok": True, "tls_ok": True, "registered": True,
                    "needs_bootstrap": False, "code": "", "detail": ""}

        monkeypatch.setattr(app_state.circles, "test_relay", fake_test)
        response = client.post(f"/api/circles/{cid}/relay/test", json={
            "link": f"relay://relay.example.org:8765#sha256={PIN}&code=ABC-123"})
        assert response.status_code == 200, response.text
        assert response.json()["registered"] is True
        assert calls["relay"] == address()
        assert calls["code"] == "ABC-123"
        assert app_state.circles.manifests[cid].get("relay") is None

    def test_connectivity_and_self_probe_routes(self, app_state):
        client = make_client(app_state)
        circle = client.post("/api/circles", json={"name": "Taller"}).json()
        cid = circle["circle_id"]
        view = client.get("/api/circles/connectivity")
        assert view.status_code == 200, view.text
        summary = view.json()["summary"]
        assert summary["circles"] == 1 and summary["members"] == 1
        row = view.json()["circles"][0]["members"][0]
        assert row["is_self"] is True
        probe = client.post(f"/api/circles/{cid}/probe")
        assert probe.status_code == 200, probe.text
        assert probe.json()["ok"] is True
        assert probe.json()["self"] is True
