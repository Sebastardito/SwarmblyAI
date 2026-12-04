# SPDX-License-Identifier: AGPL-3.0-only
"""Beta-over-the-internet UI wiring (0.9.0): relay, connectivity, updates, join."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "swarmbly_app" / "web"


def strings(language: str) -> dict:
    return json.loads((ROOT / "i18n" / f"{language}.json").read_text(
        encoding="utf-8"))


def walk(node, prefix=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from walk(value, f"{prefix}.{key}" if prefix else key)
    else:
        yield prefix, node


def test_english_and_spanish_have_the_same_update_join_and_connectivity_keys():
    english = dict(walk(strings("en")))
    spanish = dict(walk(strings("es")))
    for prefix in ("updates", "join", "circle.reach", "circle.reason",
                   "circle.col.member", "circle.col.reach",
                   "circle.col.handshake", "circle.col.rtt",
                   "circle.col.reason", "setting.updates__"):
        en = {k: v for k, v in english.items() if k.startswith(prefix)}
        es = {k: v for k, v in spanish.items() if k.startswith(prefix)}
        assert en, prefix
        assert set(en) == set(es), prefix
        for key in en:
            assert str(en[key]).strip(), ("en", key)
            assert str(es[key]).strip(), ("es", key)


def test_the_update_setting_is_explained_and_off_by_default():
    from swarmbly_app.config import DEFAULTS

    assert DEFAULTS["updates"]["enabled"] is False
    english = strings("en")
    help_text = english["setting"]["updates__enabled"]["help"]
    assert "no identifier" in help_text
    assert "never installed automatically" in help_text
    spanish = strings("es")
    assert "identificadores" in spanish["setting"]["updates__enabled"]["help"]


def test_the_swarm_view_has_the_connectivity_panel_and_relay_test():
    script = (ROOT / "js" / "monitor.js").read_text(encoding="utf-8")
    assert "/api/circles/connectivity" in script
    assert "/relay/test" in script
    assert "/probe" in script
    assert "circle.reason." in script
    assert "renderConnectivity" in script


def test_first_run_join_guide_has_three_steps_and_calls_the_real_endpoints():
    script = (ROOT / "js" / "join.js").read_text(encoding="utf-8")
    assert 'STEPS = ["model", "join", "test"]' in script
    assert "/api/circles/accept" in script
    assert "/probe" in script
    assert "circle.connectivity" not in script
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="update-banner"' in html
    assert 'src="/js/join.js"' in html


def test_invitation_links_are_offered_without_putting_the_relay_code_in_them():
    script = (ROOT / "js" / "monitor.js").read_text(encoding="utf-8")
    assert "#join=" in script
    assert "circle.copyLink" in script
    assert "enrolment_code" in script
    # JoinGuide is a top-level lexical binding, not a window property.
    assert 'typeof JoinGuide !== "undefined"' in script


def test_no_absolute_developer_path_is_committed_in_the_new_ui():
    for relative in ("js/join.js", "js/monitor.js", "i18n/en.json",
                     "i18n/es.json", "index.html"):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert "/Users/" not in text, relative
