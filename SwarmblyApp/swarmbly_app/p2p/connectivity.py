# SPDX-License-Identifier: AGPL-3.0-only
"""Per-member connectivity: metadata only, never prompts or content (0.9.0).

The Swarm view answers one question for a beta volunteer: *how is each person
in this circle reached right now, and if not, why?* The answer is assembled
from state the P2P layer already keeps — the signed manifest, the peer table,
the relay supervisor and the last completed handshake — plus a content-free
probe on the signed control plane. Nothing here reads a message body.

The module is deliberately pure: ``CircleService`` snapshots its state and
passes it in, so the rules can be tested without sockets. Reason codes are
stable and translated by the UI.
"""

from __future__ import annotations

from typing import Any

# Reachability of one current member.
REACH_SELF = "self"
REACH_DIRECT_LAN = "direct_lan"
REACH_DIRECT_ADDRESS = "direct_address"
REACH_RELAY = "relay"
REACH_UNREACHABLE = "unreachable"
# 0.10.0b2: no connection is open and none has failed yet. Peers connect on
# demand (a question, a probe, or right after pairing), so «not tried» must
# not read as «unreachable».
REACH_IDLE = "idle"

# Plain-language reasons; the UI owns the sentence and the language.
R_RELAY_UNREACHABLE = "relay_unreachable"
R_PIN_MISMATCH = "pin_mismatch"
R_NOT_IN_MANIFEST = "not_in_current_manifest"
R_REVOKED = "revoked"
R_OFFLINE = "member_offline"
R_VERSION_MISMATCH = "version_mismatch"
R_NOT_TRIED = "not_tried"

REACHABILITIES = (REACH_SELF, REACH_DIRECT_LAN, REACH_DIRECT_ADDRESS,
                  REACH_RELAY, REACH_UNREACHABLE, REACH_IDLE)
REASONS = (R_RELAY_UNREACHABLE, R_PIN_MISMATCH, R_NOT_IN_MANIFEST, R_REVOKED,
           R_OFFLINE, R_VERSION_MISMATCH, R_NOT_TRIED)

_BAD_RELAY_STATES = ("down", "error", "refused", "limited", "off")


def peer_manifest_version(peer: Any, circle_id: str) -> int | None:
    """The manifest version a connected peer claims for one circle."""
    advertisement = getattr(peer, "advertisement", None) or {}
    for item in advertisement.get("circle_versions") or []:
        if not isinstance(item, dict) or item.get("circle_id") != circle_id:
            continue
        version = item.get("version")
        if isinstance(version, int) and not isinstance(version, bool):
            return version
    return None


def is_connected(peer: Any) -> bool:
    return bool(peer is not None and getattr(peer, "connected", False)
                and getattr(peer, "authenticated", False))


def reachability(peer: Any) -> str:
    """How a currently connected peer is reached."""
    if not is_connected(peer):
        return REACH_UNREACHABLE
    if getattr(peer, "transport", "direct") == "relayed":
        return REACH_RELAY
    if getattr(peer, "source", "") == "mdns":
        return REACH_DIRECT_LAN
    return REACH_DIRECT_ADDRESS


def reason_for(peer: Any, manifest: dict[str, Any],
               relay_state: dict[str, Any] | None) -> str:
    """Why a member is not reachable, in priority order."""
    if is_connected(peer):
        if getattr(peer, "admitted", True):
            return ""
        claimed = peer_manifest_version(peer, str(manifest.get("circle_id") or ""))
        if claimed is not None and claimed < int(manifest.get("version") or 1):
            return R_VERSION_MISMATCH
        return R_NOT_IN_MANIFEST
    state = relay_state or {}
    relay = manifest.get("relay")
    if isinstance(relay, dict) and relay.get("host"):
        if state.get("security_warning"):
            return R_PIN_MISMATCH
        if str(state.get("status") or "") in _BAD_RELAY_STATES:
            return R_RELAY_UNREACHABLE
    if peer is not None:
        claimed = peer_manifest_version(peer, str(manifest.get("circle_id") or ""))
        if claimed is not None and claimed < int(manifest.get("version") or 1):
            return R_VERSION_MISMATCH
    return R_OFFLINE


def _member_row(*, circle: dict[str, Any], member: dict[str, Any],
                peer: Any, relay_state: dict[str, Any] | None,
                self_node: str, now: float,
                attempt: dict[str, Any] | None = None) -> dict[str, Any]:
    node_id = str(member.get("node_id") or "")
    if node_id == self_node:
        return {
            "node_id": node_id, "node_id_short": node_id[:12],
            "name": str(member.get("name") or ""),
            "label": str(member.get("label") or member.get("name") or ""),
            "is_self": True,
            "role": "owner" if node_id == circle.get("owner") else "member",
            "reachability": REACH_SELF, "connected": True, "admitted": True,
            "transport": "self", "source": "", "rtt_ms": None,
            "last_handshake_at": None, "last_seen_at": None,
            "reason": "", "member": True,
            "manifest_version": int(circle.get("version") or 0),
        }
    connected = is_connected(peer)
    reach = reachability(peer)
    reason = reason_for(peer, circle, relay_state)
    # Not connected and nothing failed since the last success (or ever):
    # the honest answer is «no connection open yet», not «unreachable». A
    # relay or pin problem is still shown as it is.
    if (not connected and reason == R_OFFLINE
            and not (attempt and not attempt.get("ok"))):
        reach, reason = REACH_IDLE, R_NOT_TRIED
    return {
        "node_id": node_id, "node_id_short": node_id[:12],
        "name": str(member.get("name") or ""),
        "label": str(member.get("label") or member.get("name") or ""),
        "is_self": False,
        "role": "owner" if node_id == circle.get("owner") else "member",
        "reachability": reach,
        "connected": connected,
        "admitted": bool(connected and getattr(peer, "admitted", False)),
        "transport": str(getattr(peer, "transport", "") or
                         ("unreachable" if not connected else "direct")),
        "source": str(getattr(peer, "source", "") or ""),
        "rtt_ms": getattr(peer, "rtt_ms", None),
        "last_handshake_at": getattr(peer, "handshake_at", None),
        "last_seen_at": (getattr(peer, "last_seen", None)
                         if peer is not None else None),
        "reason": reason,
        "last_attempt_at": (attempt or {}).get("at"),
        "member": True,
        "manifest_version": int(circle.get("version") or 0),
    }


def _departed_row(*, circle: dict[str, Any], record: dict[str, Any],
                  peer: Any) -> dict[str, Any]:
    node_id = str(record.get("node_id") or "")
    return {
        "node_id": node_id, "node_id_short": node_id[:12],
        "name": str(record.get("name") or ""), "is_self": False,
        "role": "member", "reachability": REACH_UNREACHABLE,
        "connected": False, "admitted": False, "transport": "unreachable",
        "source": "", "rtt_ms": None,
        "last_handshake_at": getattr(peer, "handshake_at", None),
        "last_seen_at": getattr(peer, "last_seen", None),
        "reason": R_REVOKED, "member": False,
        "removed_at": record.get("removed_at"),
        "manifest_version": int(circle.get("version") or 0),
    }


def build_payload(*, node_id: str, node_name: str,
                  circles: list[dict[str, Any]],
                  peers: dict[str, Any],
                  relay_states: dict[str, dict[str, Any]],
                  departed: dict[str, dict[str, dict[str, Any]]],
                  now: float,
                  attempts: dict[str, dict[str, Any]] | None = None
                  ) -> dict[str, Any]:
    """Assemble the connectivity view from already-normalised state."""
    out: list[dict[str, Any]] = []
    total = reachable = 0
    by_reach: dict[str, int] = {}
    reasons: set[str] = set()
    for circle in circles:
        circle_id = str(circle.get("circle_id") or "")
        relay_state = relay_states.get(circle_id) or {}
        rows = [
            _member_row(circle=circle, member=member,
                        peer=peers.get(str(member.get("node_id") or "")),
                        relay_state=relay_state, self_node=node_id, now=now,
                        attempt=(attempts or {}).get(
                            str(member.get("node_id") or "")))
            for member in circle.get("members") or []
            if isinstance(member, dict)
        ]
        gone = [
            _departed_row(circle=circle, record=record,
                          peer=peers.get(str(record.get("node_id") or "")))
            for record in (departed.get(circle_id) or {}).values()
            if isinstance(record, dict)
            and str(record.get("node_id") or "")
            not in {str(m.get("node_id") or "") for m in circle.get("members") or []}
        ]
        gone.sort(key=lambda row: str(row.get("removed_at") or ""), reverse=True)
        for row in rows:
            total += 1
            by_reach[row["reachability"]] = by_reach.get(row["reachability"], 0) + 1
            if row["reachability"] not in (REACH_UNREACHABLE, REACH_SELF,
                                           REACH_IDLE):
                reachable += 1
            if row["reason"]:
                reasons.add(str(row["reason"]))
        for row in gone:
            reasons.add(R_REVOKED)
        out.append({"circle_id": circle_id,
                    "circle_name": str(circle.get("name") or ""),
                    "version": int(circle.get("version") or 0),
                    "members": rows,
                    "departed": gone})
    return {
        "node_id": node_id,
        "node_name": node_name,
        "generated_at": int(now),
        "circles": out,
        "summary": {
            "circles": len(out),
            "members": total,
            "reachable": reachable,
            "unreachable": by_reach.get(REACH_UNREACHABLE, 0),
            "idle": by_reach.get(REACH_IDLE, 0),
            "by_reachability": by_reach,
            "reason_codes": sorted(reasons),
        },
    }
