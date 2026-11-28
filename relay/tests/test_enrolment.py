# SPDX-License-Identifier: AGPL-3.0-only
"""Operator enrolment codes: hashing, expiry, CLI and state file."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from relay.admin import main
from relay.enrolment import (EnrolmentError, EnrolmentStore, code_hash,
                             default_state_path, parse_ttl)


def test_issue_code_stores_only_a_hash(tmp_path):
    store = EnrolmentStore(tmp_path / "operator-state.json")
    code, record = store.issue(label="Beta circle", ttl="72h", max_members=20)
    assert code.startswith("swe1_")
    assert record.id in code
    assert len(code.split("_", 2)[2]) >= 40
    raw = (tmp_path / "operator-state.json").read_text(encoding="utf-8")
    assert code not in raw
    assert code.split("_", 2)[2] not in raw
    data = json.loads(raw)
    assert data["version"] == 1
    stored = data["codes"][0]
    assert stored["hash"] == code_hash(code)
    assert stored["label"] == "Beta circle"
    assert stored["max_members"] == 20
    assert stored["used_at"] is None
    assert (tmp_path / "operator-state.json").stat().st_mode & 0o777 == 0o600
    assert store.find(code).id == record.id
    assert store.find("swe1_wrong") is None


def test_code_lifecycle_and_public_view(tmp_path):
    store = EnrolmentStore(tmp_path / "state.json")
    code, record = store.issue(label="Lifecycle", ttl="1h")
    assert record.status() == "unused"
    public = record.public()
    assert "hash" not in public
    assert public["used_by"] == ""
    assert store.mark_used(record.id, circle_id="circle-abcdef1234567890",
                           node_id="node-abcdef1234567890") is not None
    used = store.get(record.id)
    assert used is not None and used.status() == "used"
    assert store.mark_used(record.id, circle_id="x", node_id="y") is None
    assert store.find(code) is not None  # find returns the used record
    assert not store.find(code).active()


def test_expired_and_revoked_codes_are_not_active(tmp_path):
    store = EnrolmentStore(tmp_path / "state.json")
    now = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    code, record = store.issue(label="Expired", ttl="1h", now=now)
    assert not record.active(now + dt.timedelta(hours=2))
    assert record.status(now + dt.timedelta(hours=2)) == "expired"
    other_code, other = store.issue(label="Revoked", ttl="1h", now=now)
    store.revoke(other.id, now=now)
    assert store.find(other_code).status(now) == "revoked"
    assert not store.find(other_code).active(now)


def test_parse_ttl_units():
    assert parse_ttl("72h") == dt.timedelta(hours=72)
    assert parse_ttl("30m") == dt.timedelta(minutes=30)
    assert parse_ttl("7d") == dt.timedelta(days=7)
    assert parse_ttl("1w") == dt.timedelta(weeks=1)
    assert parse_ttl("90") == dt.timedelta(seconds=90)
    with pytest.raises(EnrolmentError):
        parse_ttl("forever")
    with pytest.raises(EnrolmentError):
        parse_ttl("0h")


def test_default_state_path_follows_the_manifest_directory(tmp_path):
    directory = tmp_path / "circles"
    assert default_state_path([directory]) == directory / "operator-state.json"
    assert default_state_path([tmp_path / "one.json"]) == tmp_path / "operator-state.json"
    assert default_state_path([]) is None


def test_cli_issue_list_revoke_and_json(tmp_path, capsys):
    state = tmp_path / "state" / "operator-state.json"
    assert main(["--state", str(state), "issue-code", "--label", "CLI circle",
                 "--ttl", "48h", "--max-members", "12"]) == 0
    out = capsys.readouterr().out
    assert "swe1_" in out
    code = next(line.strip() for line in out.splitlines()
                if line.strip().startswith("swe1_"))
    assert code in out
    assert main(["--state", str(state), "list"]) == 0
    listing = capsys.readouterr().out
    assert "CLI circle" in listing
    assert "unused" in listing
    record_id = code.split("_")[1]
    assert main(["--state", str(state), "revoke", record_id]) == 0
    assert "revoked" in capsys.readouterr().out
    assert main(["--state", str(state), "revoke", "deadbeef00"]) == 1
    # Options after the subcommand work too.
    assert main(["list", "--state", str(state), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["status"] == "revoked"


def test_corrupt_state_fails_closed(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{not json", encoding="utf-8")
    store = EnrolmentStore(path)
    with pytest.raises(EnrolmentError):
        store.list()
    assert store.find("swe1_anything") is None
    # issue() refuses to overwrite an unreadable state file
    with pytest.raises(EnrolmentError):
        store.issue(label="Again")
    assert path.read_text(encoding="utf-8") == "{not json"
