"""0.10.0b5: Manual asks before every step; Automatic takes them all.

Decision of the maintainer (30 December 2026): one choice, not a switch per
question. What the word lists recognise as personal is kept in both modes.
"""

from __future__ import annotations

import pytest

from swarmbly_app import supervision
from swarmbly_app.config import DEFAULTS
from test_consent import (ITEMS, LANGUAGES, ask,  # noqa: F401
                          finished, message, pair)

pytestmark = pytest.mark.real_consent

SPECIES = ("For each species, say its current public status:\n"
           "1. Mimus trifasciatus\n2. Panthera onca\n3. Puma concolor")
NAMES = ["Mimus trifasciatus", "Panthera onca", "Puma concolor"]


@pytest.fixture()
def looked(monkeypatch):
    """Every public step the app takes, without leaving the test."""
    out: list[tuple[str, object]] = []
    monkeypatch.setattr("swarmbly_app.local_context.public_evidence",
                        lambda ents, *a, **k: (out.append(
                            ("names", [e["name"] for e in ents])), ([], None))[1])
    monkeypatch.setattr("swarmbly_app.engine.evidence.local_batch",
                        lambda text, *a, **k: (out.append(("batch", text)), ("", None))[1])
    monkeypatch.setattr("swarmbly_app.web_search.search",
                        lambda query, *a, **k: (out.append(("search", query)), {
                            "query": query, "results": [], "errors": [], "variants": [],
                            "topic": [], "dropped_unrelated": 0, "providers": []})[1])
    return out


@pytest.fixture()
def alone(app_state, monkeypatch, looked):
    """One computer, tier GLOBAL, public evidence on."""
    from conftest import FakeBackend
    fake = FakeBackend()
    app_state.backends.resolve = lambda cfg=None: fake
    app_state.config.update({"privacy.tier": "GLOBAL", "evidence.enabled": True,
                             "model.model_name": "fake-model:1b"})
    yield app_state


def test_the_shipped_mode_is_manual():
    assert DEFAULTS["privacy"]["supervision"] == "manual"
    assert DEFAULTS["privacy"]["public_lookup_consent"] == "ask"
    assert supervision.mode({}) == "manual"
    assert supervision.mode({"privacy": {"supervision": "nonsense"}}) == "manual"
    assert supervision.mode({"privacy": {"supervision": "manual"}}, "automatic") == "automatic"


def test_manual_asks_before_looking_names_up(alone, looked):
    conv, mid, card = ask(alone, SPECIES)
    assert card["kind"] == "lookup" and card["lookups"] == NAMES
    assert looked == []
    assert alone.chat.answer_send(conv, mid, card["id"], False)
    assert finished(alone, conv, mid)["meta"]["status"] == "done"
    assert looked == []


def test_manual_looks_up_only_what_was_approved_and_asks_once(alone, looked):
    conv, mid, card = ask(alone, SPECIES)
    assert alone.chat.answer_send(conv, mid, card["id"], True)
    done = finished(alone, conv, mid)
    assert done["meta"]["status"] == "done"
    assert looked and all(kind != "search" for kind, _what in looked)
    assert done["meta"]["receipt"]["consentimiento"]["base"] == "lo pediste en esta pregunta" \
        or not done["meta"]["receipt"]["consentimiento"]["otorgado"]


def test_automatic_takes_the_public_steps_without_a_card(alone, looked):
    alone.config.update({"privacy.supervision": "automatic"})
    conv, mid, card = ask(alone, SPECIES)
    assert card == {}
    assert finished(alone, conv, mid)["meta"]["status"] == "done"
    assert [kind for kind, _what in looked if kind == "search"], looked


def test_automatic_keeps_what_the_lists_recognise_as_personal(alone, looked):
    alone.config.update({"privacy.supervision": "automatic"})
    text = ("Mi diagnóstico médico es confidencial: ¿cuál es el estado actual de "
            "Mimus trifasciatus según fuentes públicas?")
    conv, mid, card = ask(alone, text)
    assert card == {}
    meta = finished(alone, conv, mid)["meta"]
    assert looked == [], meta


def test_the_mode_can_be_chosen_for_one_message(alone, looked):
    conv, mid, card = ask(alone, SPECIES, supervision_mode="automatic")
    assert card == {} and finished(alone, conv, mid)["meta"]["supervision"] == "automatic"
    _conv, _mid, card = ask(alone, SPECIES)
    assert card["kind"] == "lookup"
    alone.chat.answer_send(_conv, _mid, card["id"], False)
    finished(alone, _conv, _mid)


def test_automatic_sends_to_the_circle_without_a_card(pair):
    member, owner, _model, sent = pair
    member.config.update({"privacy.supervision": "automatic"})
    conv, mid, card = ask(member, "For each word, give its plural:\n1. fox\n2. ox\n3. mouse")
    assert card == {}
    meta = finished(member, conv, mid)["meta"]
    assert meta["executed"] == "distributed" and meta["supervision"] == "automatic"
    assert {node for node, _p in sent} == {owner.identity.node_id}


def test_automatic_still_sends_nothing_with_the_local_tier(pair, monkeypatch):
    from swarmbly_app.engine.orchestrator import Orchestrator
    member, _owner, _model, sent = pair
    monkeypatch.setattr(Orchestrator, "_classify", lambda self, text, cfg: {
        "tier": "LOCAL", "source": "test", "rationale": ""})
    member.config.update({"privacy.supervision": "automatic"})
    conv, mid, _card = ask(member, LANGUAGES["fr"] + ITEMS)
    assert finished(member, conv, mid)["meta"]["executed"] == "local"
    assert sent == []


def test_tools_ask_in_automatic_too(alone):
    """D-011: the adapter never reads the supervision mode."""
    import inspect
    from swarmbly_app import agent_adapter
    assert "supervision" not in inspect.getsource(agent_adapter)
