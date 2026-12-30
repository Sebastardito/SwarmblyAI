"""0.10.0b5: Manual asks before every step; Automatic takes them all.

Decision of the maintainer (30 December 2026): one choice, not a switch per
question. What the word lists recognise as personal is kept in both modes.
"""

from __future__ import annotations

import pytest

from swarmbly_app import supervision
from swarmbly_app.config import DEFAULTS
from swarmbly_app.engine.evidence import local_batch as _LOCAL_BATCH
from test_consent import (ITEMS, LANGUAGES, ask,  # noqa: F401
                          finished, message, pair)
from test_relay import wait_for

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


# -- found by the second independent review (30 December 2026) ----------------------

AUTO = {"privacy.supervision": "automatic"}


def _run(state, text, mode="local", **kw):
    conv = kw.pop("conv", None) or state.chat.create_conversation(
        mode=mode, **({"project_id": kw.pop("project")} if "project" in kw else {}))
    _user, placeholder = state.chat.send(conv["id"], text, mode=mode, **kw)
    return conv, finished(state, conv["id"], placeholder["id"])["meta"]


@pytest.mark.parametrize("text", [
    "My neighbour Laura Gomez is pregnant. For each option, tell me one risk:" + ITEMS,
    "Mi vecina Laura Gómez está embarazada. Para cada opción, dime un riesgo:" + ITEMS])
def test_automatic_does_not_send_what_the_receipt_calls_personal(pair, text):
    """The engine's own list says PUBLIC here; the receipt's says personal."""
    member, _owner, model, sent = pair
    member.config.update(AUTO)
    _conv, meta = _run(member, text, mode="lan")
    assert meta["executed"] == "local" and "personal" in meta["local_reason"]
    assert sent == [] and model.calls == []


def test_automatic_does_not_look_up_names_of_a_personal_batch(alone, looked):
    alone.config.update(AUTO)
    _run(alone, "My neighbour is pregnant. For each person, say one thing:\n"
                "1. Laura Gomez\n2. Peter Ruiz\n3. Ana Paz", mode="lan")
    assert looked == []


def test_automatic_does_not_search_what_the_message_before_said(alone, looked, monkeypatch):
    import swarmbly_app.local_context as local_context
    alone.config.update(AUTO)
    monkeypatch.setattr(local_context, "expand_query",
                        lambda b, m, q, *a, **k: local_context.Expansion(
                            keywords="HIV antiretroviral treatment, Laura Gomez"
                            if "HIV" in q else "treatment"))
    conv, _meta = _run(alone, "My sister Laura Gomez has HIV and nobody knows. "
                              "What should I tell her?")
    looked.clear()
    _run(alone, "And what is the current recommended treatment?", conv=conv)
    assert "HIV" not in str(looked) and "Laura" not in str(looked)


def test_automatic_page_search_is_checked_by_the_server(alone, looked):
    alone.config.update(AUTO)
    text = "Search online for treatments for my sister with schizophrenia diagnosis"
    _conv, meta = _run(alone, text, web_query="schizophrenia treatment", allow_public=True,
                       web_automatic=True)
    assert looked == []
    _conv, meta = _run(alone, "Search online for the longest rivers", allow_public=True,
                       web_query="longest rivers", web_automatic=True)
    assert ("search", "longest rivers") in looked
    assert "automático" in meta["receipt"]["consentimiento"]["base"]
    # and a page cannot claim it in Manual
    alone.config.update({"privacy.supervision": "manual"})
    looked.clear()
    _run(alone, "Search online for the longest rivers", web_query="longest rivers",
         allow_public=True, web_automatic=True)
    assert looked == []


def test_automatic_keeps_a_name_the_documents_call_private(alone, looked, tmp_path):
    from test_node_executors import _make_project
    project = _make_project(alone, tmp_path, "P", (
        "# Notes\n\nNuestro punto privado Roca Tiburcia queda al norte.\n"))
    alone.config.update({**AUTO, "lce.enabled": True})
    _run(alone, "estudios actuales sobre erosión costera en Roca Tiburcia",
         project=project.id)
    assert "Tiburcia" not in str(looked)


def test_automatic_keeps_a_list_with_a_private_name(pair, tmp_path):
    from test_node_executors import _make_project
    member, _owner, _model, sent = pair
    project = _make_project(member, tmp_path, "P", (
        "# Notes\n\nNuestro punto privado Roca Tiburcia queda al norte.\n"))
    member.config.update({**AUTO, "swarm.min_items_per_fragment": 2})
    _run(member, "", mode="lan", project=project.id, recipe="list", list_job={
        "operation": "Give the climate of each place", "where": "swarm",
        "items": ["Quito", "Roca Tiburcia", "Lima", "Cusco", "Loja", "Cuenca"]})
    assert sent == []


class _Asked:
    lang, names = "en", ["w"]

    def __init__(self):
        self.queries: list[str] = []


def test_the_card_lists_exactly_what_is_looked_up(alone, monkeypatch):
    import swarmbly_app.engine.evidence as evidence
    asked = _Asked()
    asked.lookup = lambda text, profile=None: asked.queries.append(text)
    monkeypatch.setattr(evidence, "local_batch", _LOCAL_BATCH)
    monkeypatch.setattr(evidence, "batch_provider", lambda *a, **k: asked)
    items = (["ab", "cd", "ef", "gh", "ij", "kl"]      # too short to look up
             + [f"Species{chr(65 + n)} name" for n in range(22)] + ["Laura Gomez"])
    conv, mid, card = ask(alone, "For each item, say one thing:\n" + "\n".join(
        f"{n}. {item}" for n, item in enumerate(items, 1)))
    alone.chat.answer_send(conv, mid, card["id"], True)
    finished(alone, conv, mid)
    assert asked.queries and sorted(asked.queries) == sorted(card["lookups"])


def test_the_card_shows_the_words_added_to_a_name(alone, monkeypatch):
    import urllib.parse
    import swarmbly_app.engine.evidence as evidence
    urls: list[str] = []
    monkeypatch.setattr(evidence, "local_batch", _LOCAL_BATCH)
    monkeypatch.setattr(evidence, "batch_provider", lambda lang, cfg: evidence.WikipediaEvidence(
        lang="en", timeout_s=1, max_chars=200,
        fetch=lambda url, *a: urls.append(urllib.parse.unquote_plus(url)) or {}))
    conv, mid, card = ask(alone, "For each of the following patients with HIV, state the "
                                 "country:\n1. Laura Gomez\n2. Peter Ruiz\n3. Ana Paz")
    assert "HIV" in card["topic"] and urls == []
    alone.chat.answer_send(conv, mid, card["id"], False)
    finished(alone, conv, mid)
    assert urls == []


def test_a_name_only_the_documents_have_is_not_checked_in_gbif():
    from swarmbly_app import species_check
    asked: list[str] = []

    def fetch(url, *a, **k):
        asked.append(url)
        return {}
    answer = "Mimus secretus and Mimus parvulus live there; Panthera onca does not."
    species_check.check(answer, fetch=fetch, private="Unpublished: Mimus secretus. Mimus parvulus.",
                        public="Mimus parvulus on the islands")
    assert "secretus" not in str(asked)
    assert "parvulus" in str(asked) and "onca" in str(asked)


def test_deleting_a_conversation_closes_its_question(pair):
    member, _owner, _model, sent = pair
    conv, mid, card = ask(member, "For each word, give its plural:\n1. fox\n2. ox\n3. mouse")
    member.chat.delete_conversation(conv)
    member.chat.answer_send(conv, mid, card["id"], True)
    assert wait_for(lambda: not member.chat._active, timeout=20)
    assert sent == []


def test_tools_ask_in_automatic_too(alone):
    """D-011: the adapter never reads the supervision mode."""
    import inspect
    from swarmbly_app import agent_adapter
    assert "supervision" not in inspect.getsource(agent_adapter)
