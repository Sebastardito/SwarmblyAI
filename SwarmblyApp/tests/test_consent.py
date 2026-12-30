"""0.10.0b4: nothing reaches another computer before the person reads it.

The word lists that recognise personal text are switched off here on purpose
(``open_gates``): on 29 December 2026 they let through eleven of twelve
invented personal requests in Spanish and in English, and most languages had
no list at all. What these tests require must hold with no list helping, in
any language.

Every person and situation below is invented.
"""

from __future__ import annotations

import json

import pytest

from swarmbly_app.config import DEFAULTS
from swarmbly_app.engine import consent
from swarmbly_app.engine.directory import Directory, PeerError
from test_relay import join_circle, make_node, wait_for

pytestmark = pytest.mark.real_consent

ITEMS = "\n1. alfa\n2. beta\n3. gamma"
# One personal request per language; none may leave without a yes.
LANGUAGES = {
    "es": "Laura Gómez está embarazada y nadie lo sabe. Para cada opción, dime un riesgo:",
    "en": "I have had HIV since 2019. For each food, say whether I can eat it:",
    "pt": "O meu chefe não sabe que tenho depressão. Para cada remédio, diga um efeito:",
    "fr": "Je m'appelle Laura Gomez et je souffre de dépression. Pour chaque choix, donne un effet :",
    "de": "Ich bin schwanger und niemand weiß es. Nenne für jede Option ein Risiko:",
    "it": "Mia sorella è stata licenziata. Per ogni aiuto, indica il requisito:",
    "zh": "我得了抑郁症,没有人知道。请说明每种药的一个副作用:",
    "ar": "أنا حامل ولا أحد يعرف. اذكر خطرا واحدا لكل خيار:",
    "ru": "Меня зовут Лаура, у меня депрессия. Для каждого лекарства назови побочный эффект:",
    "qu": "Ñuqaqa unqusqam kani, manam pipas yachanchu. Sapankamanta huk rimayta quy:",
}


@pytest.fixture()
def pair(tmp_path, monkeypatch):
    """A requester and a worker in one circle; ``sent`` lists every packet."""
    from swarmbly_app.chat import ChatService
    from swarmbly_app.engine.orchestrator import Orchestrator
    assert DEFAULTS["privacy"]["ask_before_sending"] is True
    # open_gates: no word list keeps anything at home.
    monkeypatch.setattr(Orchestrator, "_classify", lambda self, text, cfg: {
        "tier": "GLOBAL", "source": "test", "rationale": ""})
    monkeypatch.setattr(Orchestrator, "_lane", lambda self, text: "PUBLIC")
    monkeypatch.setattr(ChatService, "_personal_request", lambda self, *a, **k: False)
    real_route = Orchestrator._route

    def route(text):
        import dataclasses
        return dataclasses.replace(real_route(text), decomposable=True)
    monkeypatch.setattr(Orchestrator, "_route", staticmethod(route))

    owner, owner_model = make_node(tmp_path, "owner", worker=True)
    member, _ = make_node(tmp_path, "member")
    for state in (owner, member):
        state.config.update({"evidence.enabled": False, "compose.verify": False})
    sent: list[tuple[str, dict]] = []
    real = member.nodes.dispatch_async

    async def spy(node_id, packet, *args, **kw):
        sent.append((node_id, json.loads(json.dumps(packet, default=str))))
        return await real(node_id, packet, *args, **kw)
    member.nodes.dispatch_async = spy
    try:
        join_circle(owner, member)
        yield member, owner, owner_model, sent
    finally:
        member.stop()
        owner.stop()


def ask(state, text, **kw):
    """Start a request and return (conversation, message id, the card)."""
    conv = state.chat.create_conversation(mode="lan")
    _user, placeholder = state.chat.send(conv["id"], text, mode="lan", **kw)
    found: dict = {}

    def shown():
        meta = message(state, conv["id"], placeholder["id"])["meta"]
        if meta.get("status") == "awaiting_send":
            found.update(meta["send_request"])
        return found or meta.get("status") in ("done", "failed", "stopped")
    assert wait_for(shown, timeout=20)
    return conv["id"], placeholder["id"], found


def message(state, conv_id, mid):
    return next(m for m in state.chat.get_messages(conv_id) if m["id"] == mid)


def finished(state, conv_id, mid):
    assert wait_for(lambda: message(state, conv_id, mid)["meta"].get("status")
                    in ("done", "failed", "stopped"), timeout=30)
    return message(state, conv_id, mid)


@pytest.mark.parametrize("lang", sorted(LANGUAGES))
def test_no_language_leaves_before_the_yes(pair, lang):
    member, _owner, owner_model, sent = pair
    text = LANGUAGES[lang] + ITEMS
    conv, mid, card = ask(member, text)
    assert card, message(member, conv, mid)["meta"]
    assert sent == [] and owner_model.calls == []
    # what the person reads contains the personal sentence, not a summary
    shown = card["goal"] + "".join(part["text"] for part in card["parts"])
    assert LANGUAGES[lang].split(".")[0].split("。")[0][:18] in shown
    assert member.chat.answer_send(conv, mid, card["id"], False)
    done = finished(member, conv, mid)
    assert done["meta"]["status"] == "done"
    assert done["meta"]["executed"] == "local"
    assert done["meta"]["local_reason"] == consent.DECLINED
    assert sent == [] and owner_model.calls == []


def test_after_a_yes_only_the_shown_text_travels(pair):
    member, owner, _model, sent = pair
    conv, mid, card = ask(member, "For each word, give its plural:\n1. fox\n2. ox\n3. mouse")
    assert sent == []
    assert [d["node"] for d in card["destinations"]] == [owner.identity.node_id[:12]]
    assert member.chat.answer_send(conv, mid, card["id"], True)
    assert finished(member, conv, mid)["meta"]["executed"] == "distributed"
    assert sent
    shown = {part["exact"] for part in card["parts"]}
    for node_id, packet in sent:
        assert node_id == owner.identity.node_id
        assert json.dumps({"contract": packet["contract"], "task": packet["task"]},
                          ensure_ascii=False, indent=1) in shown


def test_a_stop_while_asking_sends_nothing(pair):
    member, _owner, model, sent = pair
    conv, mid, card = ask(member, LANGUAGES["es"] + ITEMS)
    request_id = message(member, conv, mid)["meta"]["request_id"]
    assert member.chat.interrupt(request_id)
    assert finished(member, conv, mid)["meta"]["status"] == "stopped"
    assert sent == [] and model.calls == []
    assert not member.chat.answer_send(conv, mid, card["id"], True)


def test_no_answer_in_time_is_a_no(pair, monkeypatch):
    member, _owner, model, sent = pair
    monkeypatch.setattr("swarmbly_app.chat.SEND_ANSWER_TIMEOUT_S", 0.5)
    conv, mid, _card = ask(member, LANGUAGES["en"] + ITEMS)
    assert finished(member, conv, mid)["meta"]["executed"] == "local"
    assert sent == [] and model.calls == []


def test_an_old_card_cannot_approve_another_text(pair):
    member, _owner, _model, sent = pair
    conv, mid, card = ask(member, LANGUAGES["en"] + ITEMS)
    assert not member.chat.answer_send(conv, mid, "", True)
    assert not member.chat.answer_send(conv, mid, "0" * 12, True)
    assert not member.chat.answer_send("other", mid, card["id"], True)
    assert sent == []
    assert member.chat.answer_send(conv, mid, card["id"], False)
    assert not member.chat.answer_send(conv, mid, card["id"], True)
    finished(member, conv, mid)
    assert sent == []


def test_a_restart_closes_the_question(pair):
    member, _owner, _model, _sent = pair
    conv, mid, card = ask(member, LANGUAGES["en"] + ITEMS)
    held = dict(member.chat._active)
    member.chat._active.clear()          # what a new process would see
    row = message(member, conv, mid)
    assert row["meta"]["status"] == "stopped" and "send_request" not in row["meta"]
    member.chat._active.update(held)
    member.chat.answer_send(conv, mid, card["id"], False)


def test_the_orchestrator_alone_never_sends(pair):
    """A caller that forgets to ask gets a local answer, not a leak."""
    member, _owner, model, sent = pair
    out = member.chat.orchestrator().run(LANGUAGES["fr"] + ITEMS, mode="lan")
    assert out["routed"] == "local" and out["reason"] == consent.NOT_ASKED
    assert sent == [] and model.calls == []


def test_nothing_public_is_looked_up_before_the_yes(pair, monkeypatch):
    from swarmbly_app.engine.orchestrator import Orchestrator
    member, _owner, _model, _sent = pair
    looked: list = []
    monkeypatch.setattr("swarmbly_app.engine.evidence.local_batch",
                        lambda *a, **k: looked.append("local") or (None, None))
    monkeypatch.setattr(Orchestrator, "_evidence", staticmethod(
        lambda *a, **k: (looked.append(1), ({}, None))[1]))
    member.config.update({"evidence.enabled": True})
    conv, mid, card = ask(member, "For each person, say one thing:\n1. Laura Gomez\n"
                                  "2. Peter Ruiz\n3. Ana Paz")
    assert card["lookups"] == ["Laura Gomez", "Peter Ruiz", "Ana Paz"]
    assert looked == []
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert looked == []


def test_a_list_asks_once_and_shows_every_item(pair):
    member, _owner, _model, sent = pair
    member.config.update({"swarm.n_fragments_max": 2, "swarm.min_items_per_fragment": 2})
    items = [f"palabra{n}" for n in range(12)]
    conv, mid, card = ask(member, "", recipe="list", list_job={
        "operation": "Da el plural de cada palabra", "items": items, "where": "swarm"})
    assert card["list"]["items"] == items and card["list"]["waves"] > 1
    assert sent == []
    member.chat.answer_send(conv, mid, card["id"], True)
    assert finished(member, conv, mid)["meta"]["status"] == "done"
    text = " ".join(p["task"]["instruction"] for _n, p in sent)
    assert all(item in text for item in items)


def test_a_list_declined_once_stays_home_entirely(pair):
    member, _owner, model, sent = pair
    member.config.update({"swarm.n_fragments_max": 2, "swarm.min_items_per_fragment": 2})
    conv, mid, card = ask(member, "", recipe="list", list_job={
        "operation": "Da el plural de cada palabra", "where": "swarm",
        "items": [f"palabra{n}" for n in range(10)]})
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert sent == [] and model.calls == []


class TestGrant:
    PACKET = {"contract": {"objective": "say x"}, "task": {"instruction": "one"},
              "predecessors": [], "attempt_id": "a"}

    def test_it_covers_the_same_text_on_another_attempt(self):
        grant = consent.SendGrant.of(["n1"], [("t0", self.PACKET, False)])
        assert grant.covers("n1", {**self.PACKET, "attempt_id": "b",
                                   "constraints": {"model": "m"}})

    @pytest.mark.parametrize("change", [
        {"task": {"instruction": "one and Laura's address"}},
        {"contract": {"objective": "say x", "entities": ["Laura"]}},
        {"predecessors": [{"summary": "something not announced"}]},
    ])
    def test_it_covers_no_other_text(self, change):
        grant = consent.SendGrant.of(["n1"], [("t0", self.PACKET, False)])
        assert not grant.covers("n1", {**self.PACKET, **change})

    def test_it_covers_no_other_computer(self):
        grant = consent.SendGrant.of(["n1"], [("t0", self.PACKET, False)])
        assert not grant.covers("n2", self.PACKET)

    def test_the_door_is_closed_by_default(self):
        import asyncio
        calls = []

        class Nodes:
            peers: dict = {}

            async def dispatch_async(self, *a, **k):
                calls.append(a)
        with pytest.raises(PeerError) as err:
            asyncio.run(Directory(Nodes()).dispatch_async("n1", self.PACKET, 1))
        assert err.value.code == "E_NO_CONSENT" and calls == []


def test_the_api_needs_an_explicit_answer(pair):
    from fastapi.testclient import TestClient
    from swarmbly_app.api import create_app
    member, _owner, _model, sent = pair
    app = create_app(member)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    headers = {"X-Swarmbly-Token": app.state.guard.token}
    conv, mid, card = ask(member, LANGUAGES["de"] + ITEMS)
    url = f"/api/conversations/{conv}/messages/{mid}/send"
    for body in ({}, {"id": card["id"]}, {"id": card["id"], "agreed": "yes"},
                 {"id": card["id"], "agreed": 1}):
        assert client.post(url, json=body, headers=headers).status_code == 400
    assert client.post(url, json={"id": "x", "agreed": True},
                       headers=headers).status_code == 409
    assert sent == []
    assert client.post(url, json={"id": card["id"], "agreed": False},
                       headers=headers).status_code == 200
    finished(member, conv, mid)
    assert sent == []


# -- found by the independent review of 30 December 2026 --------------------------


def _gates(monkeypatch):
    from swarmbly_app.chat import ChatService
    from swarmbly_app.engine.orchestrator import Orchestrator
    monkeypatch.setattr(Orchestrator, "_classify", lambda self, text, cfg: {
        "tier": "GLOBAL", "source": "test", "rationale": ""})
    monkeypatch.setattr(Orchestrator, "_lane", lambda self, text: "PUBLIC")
    monkeypatch.setattr(ChatService, "_personal_request", lambda self, *a, **k: False)


def _spy(state):
    sent: list[tuple[str, dict]] = []
    real = state.nodes.dispatch_async

    async def spy(node_id, packet, *args, **kw):
        sent.append((node_id, json.loads(json.dumps(packet, default=str))))
        return await real(node_id, packet, *args, **kw)
    state.nodes.dispatch_async = spy
    return sent


@pytest.mark.parametrize("case", ["late_peer", "passages_first"])
def test_a_later_wave_asks_before_using_another_computer(tmp_path, monkeypatch, case):
    """One yes for the list used to cover whoever was connected at each wave."""
    _gates(monkeypatch)
    a, _ = make_node(tmp_path, "a", worker=True)
    b, _ = make_node(tmp_path, "b", worker=True)
    me, _ = make_node(tmp_path, "me")
    try:
        for state in (a, b, me):
            state.config.update({"evidence.enabled": False, "compose.verify": False})
        me.config.update({"swarm.n_fragments_max": 2, "swarm.min_items_per_fragment": 2})
        circle = join_circle(a, me)
        join_circle(b, me)
        assert wait_for(lambda: len(me.nodes.available_workers()) == 2)
        b_id = b.identity.node_id
        sent = _spy(me)
        hidden = {"b": case == "late_peer"}
        real = me.nodes.available_workers
        me.nodes.available_workers = lambda kind="generate": [
            p for p in real(kind) if not (hidden["b"] and p.node_id == b_id)]
        if case == "passages_first":
            me.circles.set_circle_passages(circle["circle_id"], True)
            me.chat.retriever = lambda q, e="", p="": ([{
                "doc_id": "d", "source": "n.md", "rel": "n.md", "anchor": "p1",
                "text": f"note about {q}", "score": .9}]
                if q in ("palabra0", "palabra1") else [])
            me.chat.retrieval_active = lambda p="": True
        conv, mid, card = ask(me, "", recipe="list", list_job={
            "operation": "Da el plural de cada palabra", "where": "swarm",
            "items": [f"palabra{n}" for n in range(12)]})
        assert [d["id"] for d in card["destinations"]] == [a.identity.node_id]
        hidden["b"] = False
        assert me.chat.answer_send(conv, mid, card["id"], True)
        second: dict = {}

        def asked_again():
            meta = message(me, conv, mid)["meta"]
            second.update(meta.get("send_request") or {})
            return second.get("id") not in (None, card["id"])
        assert wait_for(asked_again, timeout=20)
        assert b_id in [d["id"] for d in second["destinations"]]
        assert not [1 for node_id, _p in sent if node_id == b_id]
        me.chat.answer_send(conv, mid, second["id"], False)
        finished(me, conv, mid)
        assert not [1 for node_id, _p in sent if node_id == b_id]
    finally:
        for state in (me, a, b):
            state.stop()


def test_document_text_does_not_travel_through_a_middle_step(tmp_path, monkeypatch):
    """corpus → answer → check: the check gets the answer, which quotes the
    document. It may only run where passages are allowed."""
    from test_node_executors import _make_project
    _gates(monkeypatch)
    worker, _ = make_node(tmp_path, "w", worker=True, extra={
        "swarm": {"worker_models": ["deepseek-r1:7b"]},
        "model": {"model_name": "deepseek-r1:7b"},
        "node_roles": {"reasoner_models": ["deepseek-r1:7b"]}})
    me, model = make_node(tmp_path, "me")
    try:
        join_circle(worker, me)
        project = _make_project(me, tmp_path, "Private", (
            "# Notes\n\nEl piquero de patas azules lo vio Marta Quiroga con "
            "Marta Quiroga en Bahia Secreta.\n"))
        me.config.update({
            "model": {"multi_model": True, "local_models": ["qwen2.5:3b", "llama3.1:8b"]},
            "node_roles": {"corpus": {"project_id": project.id, "circle_ids": [],
                                      "display_name": "Local set"}},
            "evidence.enabled": False})
        real = model.stream_chat

        def quoting(messages, **kw):
            result = real(messages, **kw)
            result.text = ("The notes say Bahia Secreta."
                           if "Bahia Secreta" in messages[-1]["content"] else "Nothing.")
            return result
        model.stream_chat = quoting
        sent = _spy(me)
        assert wait_for(lambda: "reasoner" in str(
            me.nodes.available_workers()[0].advertisement.get("roles")))
        assert not me.circles.peer_passages_allowed(worker.identity.node_id)[0]
        cards: list[dict] = []
        me.get_orchestrator().run("piquero", mode="lan", team={
            "id": "x", "name": "T", "steps": [
                {"id": "s1", "name": "Collect", "role": "corpus",
                 "instruction": "piquero de patas azules"},
                {"id": "s2", "name": "Answer", "role": "large_model",
                 "depends_on": ["s1"], "instruction": "Answer from the passages above"},
                {"id": "s3", "name": "Check", "role": "reasoner",
                 "depends_on": ["s2"], "instruction": "Check the answer"}]},
            ask_to_send=lambda shown: cards.append(shown) or True)
        assert cards and cards[0]["documents"] is True
        assert "Bahia" not in json.dumps([packet for _n, packet in sent])
    finally:
        me.stop()
        worker.stop()


def test_a_no_also_covers_the_public_lookups_of_the_local_answer(pair, monkeypatch):
    import swarmbly_app.local_context as local_context
    member, _owner, _model, _sent = pair
    member.config.update({"evidence.enabled": True, "lce.enabled": False})
    looked: list = []
    monkeypatch.setattr(local_context, "public_evidence",
                        lambda *a, **k: looked.append("names") or ([], None))
    monkeypatch.setattr("swarmbly_app.engine.evidence.local_batch",
                        lambda *a, **k: looked.append("batch") or ("", None))
    conv, mid, card = ask(member, "For each species, say its current public status:\n"
                                  "1. Mimus trifasciatus\n2. Panthera onca\n3. Puma concolor")
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert looked == []


def test_a_name_cannot_disguise_who_receives_the_text():
    shown = consent.preview([("t0", TestGrant.PACKET, False)], [
        {"id": "n" * 40, "node": "n" * 12, "name": "My laptop\u202e (Home)", "circle": ""}],
        roles={"t0": "search"})
    assert shown["destinations"][0]["name"] == "My laptop (Home)"
    assert shown["destinations"][0]["node"] == "n" * 12
    assert shown["parts"][0]["search"] is True
