# SPDX-License-Identifier: AGPL-3.0-only
"""Per-member connectivity (0.9.0): metadata and stable reason codes."""

from __future__ import annotations

from types import SimpleNamespace

from swarmbly_app.p2p import connectivity


def manifest(**overrides):
    data = {
        "circle_id": "circle_0001",
        "name": "Familia",
        "owner": "owner_node",
        "version": 3,
        "members": [
            {"node_id": "owner_node", "name": "Owner"},
            {"node_id": "member_node", "name": "Member"},
        ],
        "relay": {"host": "relay.example.org", "port": 8765,
                  "tls_cert_sha256": "a" * 64},
    }
    data.update(overrides)
    return data


def peer(**overrides):
    data = {
        "connected": True, "authenticated": True, "admitted": True,
        "transport": "direct", "source": "mdns", "rtt_ms": 12.5,
        "handshake_at": 1000.0, "last_seen": 1010.0,
        "advertisement": {"circle_versions": [
            {"circle_id": "circle_0001", "version": 3}]},
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def build(*, peers=None, relay_state=None, departed=None, attempts=None):
    circle = manifest()
    return connectivity.build_payload(
        node_id="owner_node", node_name="Owner",
        circles=[{**circle, "name": "Familia"}],
        peers=peers or {}, relay_states={"circle_0001": relay_state or {}},
        departed=departed or {}, now=2000.0, attempts=attempts)

FAILED = {"member_node": {"at": 1990.0, "ok": False, "reason": "unreachable"}}


def test_direct_lan_member_has_a_handshake_and_an_rtt():
    data = build(peers={"member_node": peer()})
    row = data["circles"][0]["members"][1]
    assert row["reachability"] == connectivity.REACH_DIRECT_LAN
    assert row["reason"] == ""
    assert row["last_handshake_at"] == 1000.0
    assert row["rtt_ms"] == 12.5
    assert data["summary"] == {
        "circles": 1, "members": 2, "reachable": 1, "unreachable": 0,
        "idle": 0, "by_reachability": {"self": 1, "direct_lan": 1},
        "reason_codes": []}


def test_relayed_member_is_named_relay_not_direct():
    row = build(peers={"member_node": peer(transport="relayed",
                                           source="inbound")})
    assert row["circles"][0]["members"][1]["reachability"] == \
        connectivity.REACH_RELAY


def test_direct_address_is_separate_from_lan_discovery():
    row = build(peers={"member_node": peer(source="manual")})
    assert row["circles"][0]["members"][1]["reachability"] == \
        connectivity.REACH_DIRECT_ADDRESS


def test_relay_down_is_the_stated_reason():
    row = build(relay_state={"status": "down", "security_warning": False})
    member = row["circles"][0]["members"][1]
    assert member["reachability"] == connectivity.REACH_UNREACHABLE
    assert member["reason"] == connectivity.R_RELAY_UNREACHABLE


def test_pin_mismatch_outranks_member_offline():
    row = build(relay_state={"status": "security_warning",
                             "security_warning": True})
    assert row["circles"][0]["members"][1]["reason"] == \
        connectivity.R_PIN_MISMATCH


def test_a_stale_manifest_version_is_named():
    old = peer(admitted=False, advertisement={"circle_versions": [
        {"circle_id": "circle_0001", "version": 2}]})
    row = build(peers={"member_node": old})
    assert row["circles"][0]["members"][1]["reason"] == \
        connectivity.R_VERSION_MISMATCH


def test_a_bootstrap_connection_without_a_claim_is_not_in_the_manifest():
    row = build(peers={"member_node": peer(admitted=False,
                                           advertisement={})})
    assert row["circles"][0]["members"][1]["reason"] == \
        connectivity.R_NOT_IN_MANIFEST


def test_absent_member_is_offline_and_departed_member_is_revoked():
    row = build(attempts=FAILED, departed={"circle_0001": {
        "gone_node": {"node_id": "gone_node", "name": "Gone",
                      "removed_at": 900.0}}})
    member = row["circles"][0]["members"][1]
    assert member["reason"] == connectivity.R_OFFLINE
    gone = row["circles"][0]["departed"][0]
    assert gone["reason"] == connectivity.R_REVOKED
    assert gone["name"] == "Gone"
    assert row["summary"]["reason_codes"] == sorted(
        {connectivity.R_OFFLINE, connectivity.R_REVOKED})


def test_self_row_is_present_and_not_counted_unreachable():
    row = build(attempts=FAILED)
    self_row = row["circles"][0]["members"][0]
    assert self_row["is_self"] is True
    assert self_row["reachability"] == connectivity.REACH_SELF
    assert row["summary"]["unreachable"] == 1


def test_a_member_nobody_has_tried_yet_is_idle_not_unreachable():
    """0.10.0b2: peers connect on demand. Before any attempt the panel says
    «no connection open, not tried yet», and the summary does not count the
    member as unreachable (the first App test across networks showed
    «unreachable» for a member that answered at once when asked)."""
    row = build()
    member = row["circles"][0]["members"][1]
    assert member["reachability"] == connectivity.REACH_IDLE
    assert member["reason"] == connectivity.R_NOT_TRIED
    assert member["last_attempt_at"] is None
    assert row["summary"]["unreachable"] == 0
    assert row["summary"]["idle"] == 1
    assert row["summary"]["reachable"] == 0


def test_a_successful_attempt_then_a_drop_is_idle_again():
    ok = {"member_node": {"at": 1500.0, "ok": True, "reason": ""}}
    member = build(attempts=ok)["circles"][0]["members"][1]
    assert member["reachability"] == connectivity.REACH_IDLE
    assert member["last_attempt_at"] == 1500.0


def test_a_failed_attempt_is_unreachable_with_its_reason():
    member = build(attempts=FAILED)["circles"][0]["members"][1]
    assert member["reachability"] == connectivity.REACH_UNREACHABLE
    assert member["reason"] == connectivity.R_OFFLINE


def test_relay_trouble_is_shown_even_before_any_attempt():
    member = build(relay_state={"status": "down"})["circles"][0]["members"][1]
    assert member["reachability"] == connectivity.REACH_UNREACHABLE
    assert member["reason"] == connectivity.R_RELAY_UNREACHABLE


def test_every_reason_and_reachability_has_a_ui_string():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "swarmbly_app" / "web" / "i18n"
    for language in ("en", "es"):
        data = json.loads((root / f"{language}.json").read_text(encoding="utf-8"))
        circle = data["circle"]
        for reach in connectivity.REACHABILITIES:
            assert str(circle["reach"][reach]).strip(), (language, reach)
        for reason in connectivity.REASONS:
            assert str(circle["reason"][reason]).strip(), (language, reason)
