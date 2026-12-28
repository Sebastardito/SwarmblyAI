# SPDX-License-Identifier: AGPL-3.0-only
"""The off-LAN relay test runs in CI with canned answers.

It starts a real relay on loopback, issues an operator enrolment code,
bootstraps a fictitious circle, pairs two nodes through the splice, runs the
off-LAN harness's canned tasks and checks that both reports are content-free.
No model, no App and no network are needed.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OFFLAN_PATH = ROOT / "bench" / "run_offlan.py"


def _load_offlan():
    spec = importlib.util.spec_from_file_location("run_offlan", OFFLAN_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_offlan"] = module
    spec.loader.exec_module(module)
    return module


offlan = _load_offlan()


def test_loopback_runs_the_offlan_harness_with_canned_answers(tmp_path, capsys):
    report = asyncio.run(offlan.run_loopback(
        out=tmp_path / "out", tasks=2, third=True, keep=False))
    printed = capsys.readouterr().out
    assert "SWARMBLY-OFFLAN-INVITE:" in printed
    assert report["connection_path"] == "relay"
    assert report["relay_hop"]["listed"] is True
    assert report["tasks"] == 2
    assert len(report["task_latency_ms"]) == 2
    assert report["task_latency_p50_ms"] >= 0
    assert report["bytes"]["sent"] > 0
    assert report["bytes"]["received"] > 0
    assert report["nonmember_refused"] is True
    assert report["receipt"]["circle_name"] == offlan.TEST_CIRCLE_NAME
    assert report["receipt"]["member_name"] == offlan.TEST_MEMBER_NAME
    assert report["receipt"]["relay_hop"].startswith("127.0.0.1:")
    for name in ("owner-report.json", "member-report.json", "summary.json",
                 "summary.md"):
        assert (tmp_path / "out" / name).is_file()
    owner = json.loads((tmp_path / "out" / "owner-report.json").read_text())
    member = json.loads((tmp_path / "out" / "member-report.json").read_text())
    for payload in (owner, member):
        text = json.dumps(payload)
        assert "river gauge" not in text
        assert "orchard row" not in text
        assert "canned-result-" not in text
        assert "member_key" not in text
        assert payload["content"].startswith("none")
        assert len(payload["circle"]["owner"]) == 12
        assert len(payload["circle"]["member"]) == 12
    assert owner["role"] == "owner"
    assert member["role"] == "member"


def test_invitation_round_trip_and_validation():
    payload = {
        "type": "swarmbly-offlan", "v": 1, "circle_id": "circle-x",
        "circle_name": "Test", "owner": "owner",
        "relay": {"host": "relay.example", "port": 8765,
                  "tls_cert_sha256": "ab" * 32},
        "manifest": {"manifest": {}, "sig": "x"},
    }
    code = offlan.encode_invitation(payload)
    assert offlan.decode_invitation(code)["circle_id"] == "circle-x"
    assert offlan.decode_invitation(offlan.INVITE_PREFIX + code)["circle_id"] \
        == "circle-x"
    with pytest.raises(offlan.OffLanError):
        offlan.decode_invitation("not-a-code")


def test_both_roles_count_the_bytes_they_send_and_receive(tmp_path):
    asyncio.run(offlan.run_loopback(out=tmp_path / "out", tasks=3, third=False, keep=False))
    owner = json.loads((tmp_path / "out" / "owner-report.json").read_text())
    member = json.loads((tmp_path / "out" / "member-report.json").read_text())
    # requests one way, replies the other: each side sees both directions
    assert owner["bytes"]["received"] == member["bytes"]["sent"] > 0
    assert owner["bytes"]["sent"] == member["bytes"]["received"] > 0


def test_an_app_0_9_invitation_is_read():
    import base64
    import zlib
    body = {"type": "circle_invitation", "v": "0.2", "circle_id": "c" * 22, "owner": "o" * 43,
            "endpoints": ["127.0.0.1:9765"], "expires_at": 4102444800, "nonce": "n" * 22,
            "relay": {"host": "relay.example.org", "port": 8765, "tls_cert_sha256": "ab" * 32},
            "sig": "s" * 86}
    packed = base64.urlsafe_b64encode(zlib.compress(json.dumps(body).encode(), 9)).decode().rstrip("=")
    for text in (f"SWC1.{packed}", f"{offlan.INVITE_PREFIX}SWC1.{packed}"):
        decoded = offlan.decode_app_invitation(text)
        assert decoded["circle_id"] == "c" * 22
        assert offlan.relay_address(decoded["relay"]).port == 8765
    import pytest
    with pytest.raises(offlan.OffLanError):
        offlan.decode_app_invitation("SWC1.not-zlib")
