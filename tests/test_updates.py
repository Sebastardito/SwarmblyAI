# SPDX-License-Identifier: AGPL-3.0-only
"""Opt-in update notice (0.9.0): one public check, verified download."""

from __future__ import annotations

import hashlib
import json
import time

import pytest

from swarmbly_app import egress
from swarmbly_app.updates import (
    UpdateError,
    is_newer,
    parse_checksums,
    safe_public_url,
    version_tuple,
)
from test_api_lce import make_client

PAYLOAD = b"installer-bytes-that-must-not-run"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


def release(**overrides):
    data = {
        "tag_name": "v0.10.1",
        "name": "0.10.1 — beta over the internet",
        "html_url": "https://github.com/Sebastardito/SwarmblyApp/"
                    "releases/tag/v0.10.1",
        "published_at": "2026-12-01T00:00:00Z",
        "assets": [
            {"name": "Swarmbly-0.10.1.dmg", "size": len(PAYLOAD),
             "browser_download_url":
                 "https://github.com/Sebastardito/SwarmblyApp/releases/"
                 "download/v0.10.1/Swarmbly-0.10.1.dmg"},
            {"name": "SHA256SUMS", "size": 120,
             "browser_download_url":
                 "https://github.com/Sebastardito/SwarmblyApp/releases/"
                 "download/v0.10.1/SHA256SUMS"},
        ],
    }
    data.update(overrides)
    return data


def enable(state):
    state.config.update({"updates": {"enabled": True}})


def checked(state, monkeypatch, payload=None):
    monkeypatch.setattr(
        state.updates, "_http_text",
        lambda url, limit: json.dumps(payload or release()))
    enable(state)
    return state.updates.check_now()


def test_version_ordering_including_prereleases():
    assert version_tuple("v0.9.0") == (0, 9, 0, 1)
    assert version_tuple("0.9.0-beta.1")[3] == 0
    assert is_newer("0.9.0", "0.8.1") is True
    assert version_tuple("0.9.0b1") == (0, 9, 0, 0)
    assert is_newer("0.9.0", "0.9.0b1") is True
    assert is_newer("0.9.0b1", "0.8.2") is True
    assert is_newer("v0.9.0-beta.1", "0.9.0") is False
    assert is_newer("0.8.1", "0.8.1") is False
    assert is_newer("not a version", "0.8.1") is False


def test_checksums_accept_both_common_formats():
    text = (f"{DIGEST}  Swarmbly-0.9.0.dmg\n"
            f"SHA256 (Swarmbly-0.9.0.zip) = {'c' * 64}\n"
            f"{'d' * 64} *Other.tar.gz\n")
    found = parse_checksums(text)
    assert found["Swarmbly-0.9.0.dmg"] == DIGEST
    assert found["Swarmbly-0.9.0.zip"] == "c" * 64
    assert found["Other.tar.gz"] == "d" * 64


def test_only_https_or_loopback_http_is_accepted():
    assert safe_public_url("https://api.github.com/releases")
    assert safe_public_url("http://127.0.0.1:9999/releases")
    with pytest.raises(UpdateError):
        safe_public_url("http://api.github.com/releases")
    with pytest.raises(UpdateError):
        safe_public_url("https://user:pass@api.github.com/releases")


def test_the_scheduler_is_due_at_start_and_after_the_interval(app_state):
    service = app_state.updates
    assert service._due() is True
    service.last_check_at = time.time()
    assert service._due() is False
    service.last_check_at -= service.interval_s() + 1
    assert service._due() is True
    service.start()
    service.start()          # idempotent
    service.stop()


def test_disabled_by_default_sends_nothing(app_state, monkeypatch):
    calls = []
    monkeypatch.setattr(app_state.updates, "_http_text",
                        lambda url, limit: calls.append(url) or "{}")
    with pytest.raises(UpdateError) as exc:
        app_state.updates.check_now()
    assert exc.value.code == "disabled"
    assert calls == []


def test_check_shows_a_newer_release_and_records_the_egress(app_state,
                                                            monkeypatch):
    data = checked(app_state, monkeypatch)
    assert data["banner"] is True
    assert data["latest"]["version"] == "0.10.1"
    assert data["latest"]["is_newer"] is True
    assert data["latest"]["notes_url"].startswith("https://github.com/")
    # The sanitised status never carries asset URLs.
    assert all("url" not in asset for asset in data["latest"]["assets"])
    receipt = data["receipts"][-1]
    assert receipt["outcome"] == "ok"
    destination = receipt["destinations"][0]
    assert destination["host"] == "api.github.com"
    assert destination["class"] == egress.THIRD_PARTY
    assert destination["kind"] == egress.UPDATE


def test_the_release_check_is_allowed_as_a_content_free_third_party_call():
    ok, why = egress.Policy().allows(egress.THIRD_PARTY, "api.github.com",
                                     egress.UPDATE)
    assert ok is True and why == ""


def test_dismiss_hides_the_banner_until_the_next_version(app_state, monkeypatch):
    checked(app_state, monkeypatch)
    assert app_state.updates.banner() is True
    data = app_state.updates.dismiss("0.10.1")
    assert data["banner"] is False
    assert app_state.config.get("updates.dismissed_version") == "0.10.1"


def test_download_is_written_only_after_the_checksum_matches(app_state,
                                                             monkeypatch):
    checked(app_state, monkeypatch)
    monkeypatch.setattr(app_state.updates, "_http_text",
                        lambda url, limit:
                        f"{DIGEST}  Swarmbly-0.10.1.dmg\n")
    monkeypatch.setattr(app_state.updates, "_http_chunks",
                        lambda url, limit: iter([PAYLOAD]))
    saved = app_state.updates.download("Swarmbly-0.10.1.dmg")
    assert saved["installed"] is False
    assert saved["sha256"] == DIGEST
    assert saved["bytes"] == len(PAYLOAD)
    target = app_state.dirs.root / "downloads" / "Swarmbly-0.10.1.dmg"
    assert target.read_bytes() == PAYLOAD
    assert target.stat().st_mode & 0o777 == 0o600
    receipt = app_state.updates.status()["receipts"][-1]
    assert receipt["destinations"][0]["bytes"] == len(PAYLOAD)


def test_a_checksum_mismatch_leaves_no_file(app_state, monkeypatch):
    checked(app_state, monkeypatch)
    monkeypatch.setattr(app_state.updates, "_http_text",
                        lambda url, limit: f"{'0' * 64}  Swarmbly-0.10.1.dmg\n")
    monkeypatch.setattr(app_state.updates, "_http_chunks",
                        lambda url, limit: iter([b"tampered"]))
    with pytest.raises(UpdateError) as exc:
        app_state.updates.download("Swarmbly-0.10.1.dmg")
    assert exc.value.code == "checksum_mismatch"
    downloads = app_state.dirs.root / "downloads"
    assert not list(downloads.glob("*.dmg"))
    assert not list(downloads.glob("*.part"))


def test_a_release_without_checksums_is_refused(app_state, monkeypatch):
    payload = release(assets=[{
        "name": "Swarmbly-0.10.1.dmg", "size": 3,
        "browser_download_url":
            "https://github.com/Sebastardito/SwarmblyApp/releases/download/"
            "v0.10.1/Swarmbly-0.10.1.dmg"}])
    checked(app_state, monkeypatch, payload)
    with pytest.raises(UpdateError) as exc:
        app_state.updates.download("Swarmbly-0.10.1.dmg")
    assert exc.value.code == "checksum_missing"


def test_api_check_dismiss_and_download(app_state, monkeypatch):
    client = make_client(app_state)
    assert client.get("/api/updates").json()["enabled"] is False
    disabled = client.post("/api/updates/check")
    assert disabled.status_code == 403
    enable(app_state)
    monkeypatch.setattr(app_state.updates, "_http_text",
                        lambda url, limit: json.dumps(release()))
    checked_response = client.post("/api/updates/check")
    assert checked_response.status_code == 200, checked_response.text
    assert checked_response.json()["banner"] is True
    monkeypatch.setattr(app_state.updates, "_http_text",
                        lambda url, limit: f"{DIGEST}  Swarmbly-0.10.1.dmg\n")
    monkeypatch.setattr(app_state.updates, "_http_chunks",
                        lambda url, limit: iter([PAYLOAD]))
    downloaded = client.post("/api/updates/download",
                            json={"name": "Swarmbly-0.10.1.dmg"})
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.json()["installed"] is False
    dismissed = client.post("/api/updates/dismiss", json={"version": "0.10.1"})
    assert dismissed.json()["banner"] is False
