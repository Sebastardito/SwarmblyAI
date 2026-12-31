"""0.10.0b5: Manual asks before every step; Automatic takes them all.

Decision of the maintainer (30 December 2026): one choice, not a switch per
question. What the word lists recognise as personal is kept in both modes.
"""

from __future__ import annotations

import pytest

from swarmbly_app import supervision
from swarmbly_app.config import DEFAULTS
from swarmbly_app.engine.evidence import local_batch as _LOCAL_BATCH
from swarmbly_app.local_context import public_evidence as _PUBLIC_EVIDENCE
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


# -- one door to public sources (0.10.0b7) ------------------------------------------


@pytest.fixture()
def wire(alone, monkeypatch):
    """The real providers over a fake network: every URL that would leave."""
    import io
    import json
    import urllib.parse
    from swarmbly_app import test_hosts
    urls: list[str] = []

    class Reply(io.BytesIO):
        headers: dict = {}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout=None):
        url = urllib.parse.unquote_plus(req.full_url)
        urls.append(url)
        if "wbsearchentities" in url:
            name = urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query)["search"][0]
            body = {"search": [{"id": "Q1", "label": name}]}
        else:
            body = {"query": {"pages": {}}, "entities": {}, "esearchresult": {"idlist": []}}
        return Reply(json.dumps(body).encode())
    monkeypatch.setattr(test_hosts, "urlopen", urlopen)
    monkeypatch.setattr("swarmbly_app.engine.evidence.local_batch", _LOCAL_BATCH)
    monkeypatch.setattr("swarmbly_app.local_context.public_evidence", _PUBLIC_EVIDENCE)
    alone.config.update({"evidence.providers": ["wikidata", "wikipedia", "pubmed"]})
    return urls


def test_every_word_that_leaves_was_on_the_card(alone, wire):
    from swarmbly_app.egress import _words
    conv, mid, card = ask(alone, SPECIES)
    assert wire == []
    alone.chat.answer_send(conv, mid, card["id"], True)
    meta = finished(alone, conv, mid)["meta"]
    assert wire, meta
    sent = " ".join(e["valor"] for e in meta["receipt"]["envios"])
    # q1 is the identifier Wikidata answered with
    assert _words(sent) - {"q1"} <= _words(" ".join([*card["lookups"], card["topic"]]))
    assert "Panthera onca" in sent and "api.php" not in sent      # the receipt names them
    assert not [e for e in alone.chat.db.get_messages(conv) if "not approved" in str(e)]


def test_a_caller_that_forgets_to_ask_is_stopped_at_the_door():
    from swarmbly_app import egress
    from swarmbly_app.engine import providers
    door = egress.PublicDoor()
    with egress.public_door(door):
        with pytest.raises(egress.EgressDenied):
            providers._get("https://en.wikipedia.org/w/api.php?action=query&list=search"
                           "&srsearch=Laura+Gomez", 1, "x")
        with pytest.raises(egress.EgressDenied):
            egress.require_public("https://example.org/laura-gomez")
        with pytest.raises(egress.EgressDenied), egress.public_search("Laura Gomez"):
            pass
        door.approve("Panthera onca")
        egress.require_public("Panthera onca")
        with pytest.raises(egress.EgressDenied):
            egress.require_public("Panthera onca Laura Gomez")
        # short words, numbers and other scripts count as well
        for text in ("Li Wu", "Ana Paz", "李小龙", "639 555 0147"):
            with pytest.raises(egress.EgressDenied):
                egress.require_public(f"Panthera onca {text}")
        # a title a public source answered with may be asked back; the words
        # of an article may not
        egress.learn_public('{"title": "Jaguar", "extract": "Laura Gomez wrote about it"}')
        egress.require_public("Jaguar")
        with pytest.raises(egress.EgressDenied):
            egress.require_public("Laura Gomez")
        with egress.public_search("Panthera onca"):
            egress.require_public("Panthera onca conservation status")


def test_the_card_shows_the_words_added_from_the_question(alone, wire):
    conv, mid, card = ask(alone, "What is the current public conservation status of "
                                 "Mimus trifasciatus?")
    if card:
        assert card["kind"] == "lookup"
        alone.chat.answer_send(conv, mid, card["id"], False)
    finished(alone, conv, mid)
    assert wire == []


@pytest.mark.parametrize("fine", [{"privacy.ask_before_sending": False},
                                  {"privacy.public_lookup_consent": "always"}])
def test_automatic_does_not_read_the_fine_settings_of_manual(pair, fine):
    member, _owner, model, sent = pair
    member.config.update({**AUTO, **fine})
    _conv, meta = _run(member, "My neighbour Laura Gomez is pregnant. For each option, "
                               "tell me one risk:" + ITEMS, mode="lan")
    assert meta["executed"] == "local" and sent == [] and model.calls == []


def test_automatic_checks_the_query_and_the_message_before(alone, looked):
    alone.config.update(AUTO)
    _run(alone, "Search online for this", web_query="my sister schizophrenia diagnosis",
         allow_public=True, web_automatic=True)
    assert looked == []
    conv, _meta = _run(alone, "My sister has schizophrenia and nobody knows it")
    looked.clear()
    _run(alone, "Search online for treatments", conv=conv, web_query="treatments",
         allow_public=True, web_automatic=True)
    assert looked == []


def test_an_approved_search_does_not_approve_other_lookups(alone, looked):
    _conv, _meta = _run(alone, SPECIES, mode="lan", allow_public=True,
                        web_query="longest rivers")
    assert looked == [("search", "longest rivers")]


def test_automatic_checks_every_group_of_a_list(pair):
    member, _owner, _model, sent = pair
    member.config.update({**AUTO, "swarm.n_fragments_max": 2, "swarm.min_items_per_fragment": 2})
    items = [f"palabra{n}" for n in range(11)] + ["my sister's pregnancy"]
    _run(member, "", mode="lan", recipe="list", list_job={
        "operation": "Give one word for each", "items": items, "where": "swarm"})
    assert sent == []


def test_a_search_step_on_this_computer_is_asked_too(tmp_path, monkeypatch):
    """A team step with the search role can run on this computer's own pool:
    its query goes to public sources all the same."""
    from test_relay import make_node
    searched: list[str] = []
    monkeypatch.setattr("swarmbly_app.web_search.search",
                        lambda query, *a, **k: searched.append(query) or {"results": []})
    me, _model = make_node(tmp_path, "me", extra={
        "node_roles": {"search": {"enabled": True}},
        "model": {"multi_model": True, "local_models": ["qwen2.5:3b", "llama3.1:8b"]}})
    try:
        me.config.update({"evidence.enabled": True})
        cards: list[dict] = []
        team = {"id": "x", "name": "T", "steps": [
            {"id": "s1", "name": "Look", "role": "search",
             "instruction": "mockingbird islands"},
            {"id": "s2", "name": "Answer", "depends_on": ["s1"], "instruction": "Answer"}]}
        from swarmbly_app import egress
        with egress.public_door(egress.PublicDoor()):
            me.get_orchestrator().run("mockingbirds", mode="lan", team=team,
                                      ask_to_send=lambda shown: cards.append(shown) and False)
        assert cards and cards[0]["kind"] == "lookup" and cards[0]["lookups"]
        assert searched == []
        # a yes that never reached the door does not open it…
        with egress.public_door(egress.PublicDoor()):
            me.get_orchestrator().run("mockingbirds", mode="lan", team=team,
                                      ask_to_send=lambda shown: True)
        assert searched == []
        # …and one that did lets that query through
        with egress.public_door(egress.PublicDoor()) as door:
            me.get_orchestrator().run(
                "mockingbirds", mode="lan", team=team,
                ask_to_send=lambda shown: door.approve(*shown["lookups"]) or True)
        assert len(searched) == 1
    finally:
        me.stop()


def test_turning_off_the_send_question_keeps_the_lookup_question(pair, monkeypatch):
    member, _owner, _model, sent = pair
    looked: list = []
    from swarmbly_app.engine.orchestrator import Orchestrator
    monkeypatch.setattr(Orchestrator, "_evidence", staticmethod(
        lambda *a, **k: (looked.append(1), ({}, None))[1]))
    member.config.update({"evidence.enabled": True, "privacy.ask_before_sending": False})
    conv, mid, card = ask(member, "For each person, say one thing:\n1. Laura Gomez\n"
                                  "2. Peter Ruiz\n3. Ana Paz")
    assert card["kind"] == "lookup" and looked == [] and sent == []
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert looked == [] and sent


def test_the_personal_setting_asks_for_a_personal_batch(alone, looked):
    alone.config.update({"privacy.public_lookup_consent": "personal"})
    conv, mid, card = ask(alone, "My neighbour is pregnant. For each person, say one thing:"
                                 "\n1. Laura Gomez\n2. Peter Ruiz\n3. Ana Paz")
    assert card["kind"] == "lookup" and looked == []
    alone.chat.answer_send(conv, mid, card["id"], False)
    finished(alone, conv, mid)
    assert looked == []


def test_the_button_under_an_answer_covers_only_what_it_listed(alone):
    from swarmbly_app.chat import ActiveRequest
    alone.config.update({"privacy.public_lookup_consent": "ask"})
    request = ActiveRequest("r", "c", "m", allow_public=True, can_ask=False,
                            public_offer={"entities": ["Panthera onca"], "topic": ""})
    ask_it = alone.chat._ask_to_send
    assert ask_it(request, {"kind": "lookup", "lookups": ["Panthera onca"], "topic": ""})
    assert not ask_it(request, {"kind": "lookup", "lookups": ["Panthera onca"],
                                "topic": "toxoplasmosis, pregnancy"})
    assert not ask_it(request, {"kind": "lookup", "lookups": ["Laura Gomez"], "topic": ""})


def test_automatic_reads_a_result_whose_address_looks_personal():
    from swarmbly_app import egress
    from swarmbly_app.chat import _lane_for_receipt
    door = egress.PublicDoor(keeps=lambda text: _lane_for_receipt(text)["lane"] != "público")
    door.approve("malaria detection")
    with egress.public_door(door), egress.public_search("malaria detection"):
        egress.require_public("https://my.example.org/malaria/diagnosis", page=True)
        with pytest.raises(egress.EgressDenied):
            egress.require_public("my sister's diagnosis")


@pytest.mark.parametrize("text", [
    # the maintainer's own request of 30 December 2026: «buscar» is something
    # the script does, not something to look for on the internet
    "Crea un script de python con tres componentes separados pero que se vinculen para "
    "procesar una base de datos en csv. El primer script debe buscar todos los datos "
    "faltantes y poner NA, el segundo tabular las dos primeras columnas y el tercero "
    "exportar la tabla en formatos tsv y xlsx.",
    "Write a python script that looks for today's date in every row and saves the table",
    "Escribe un poema corto sobre el mar en otoño"])
def test_automatic_does_not_search_for_a_task_that_needs_no_pages(alone, looked, tmp_path,
                                                                  text):
    project = alone.projects.create("Vacío", parent=tmp_path / "p")
    alone.config.update({**AUTO, "lce.enabled": True})
    _run(alone, text, project=project.id)
    assert [x for x in looked if x[0] == "search"] == []


def test_tools_ask_in_automatic_too(alone):
    """D-011: the adapter never reads the supervision mode."""
    import inspect
    from swarmbly_app import agent_adapter
    assert "supervision" not in inspect.getsource(agent_adapter)


def test_nobody_turns_automatic_on_without_reading_its_risks():
    """The text is in both languages, and every place that offers Automatic
    goes through it."""
    import json
    from pathlib import Path

    import swarmbly_app
    web = Path(swarmbly_app.__file__).parent / "web"
    texts = {lang: json.loads((web / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
             ["supervision"] for lang in ("en", "es")}
    assert set(texts["en"]) == set(texts["es"])
    for text in texts.values():
        assert len(text["risks"].splitlines()) == len(text["when"].splitlines()) == 4
    for page in ("chat.js", "settings.js"):
        assert "Supervision.confirm()" in (web / "js" / page).read_text(encoding="utf-8")
    assert "Supervision.guide()" in (web / "js" / "wizard.js").read_text(encoding="utf-8")
