"""0.11.0: the local model divides a request, in any language, and joins it.

Two computers in one circle. The scripted model answers three things: how to
divide a request, a part, and the final answer. Everything is invented.
"""

from __future__ import annotations

import json

import pytest

from swarmbly_app.engine import understanding
from swarmbly_app.inference.base import GenerationResult
from test_consent import ask, finished, message
from test_relay import join_circle, make_node

pytestmark = [pytest.mark.real_consent, pytest.mark.real_split]

SECRET = "Vamos a cerrar Fabriluz en junio y nadie lo sabe."
REQUEST = "Compara el corcho y la lana para aislar un techo y recomienda uno."
SPLIT = {"language": "Spanish", "decision": "split", "shared": "", "parts": [
    {"task": "Explica cómo aísla el corcho.", "needs": []},
    {"task": "Explica cómo aísla la lana.", "needs": []},
    {"task": "Recomienda el corcho o la lana para un techo.", "needs": [1, 2]}]}


class Scripted:
    name = "scripted"

    def __init__(self, split, final="Corcho: 0,04. Lana: 0,035. Mejor la lana."):
        self.split, self.final = split, final
        self.asked: list[str] = []       # requests it was asked to read
        self.parts: list[str] = []       # prompts of the parts it worked on
        self.finals: list[str] = []

    def available(self):
        return True

    def list_models(self):
        return ["fake-model:1b"]

    def stream_chat(self, messages, *, model, max_tokens=1024, temperature=0.2,
                    on_delta=None, interrupt=None, system=None, schema=None,
                    helper=False, **kw):
        first, last = messages[0]["content"], messages[-1]["content"]
        if first.startswith("You decide how a request"):
            assert schema is not None and helper
            self.asked.append(last)
            text = self.split if isinstance(self.split, str) else json.dumps(self.split)
        elif first.startswith("Other helpers worked"):
            self.finals.append(last)
            return GenerationResult(text=self.final, model=model,
                                    finish_reason=getattr(self, "finish", "stop"))
        else:
            self.parts.append(last)
            text = "Aísla 0,035." if "lana" in last else "Aísla 0,04."
        if on_delta:
            on_delta(text)
        return GenerationResult(text=text, model=model, completion_tokens=5, total_ms=3)


@pytest.fixture()
def pair(tmp_path, monkeypatch):
    from swarmbly_app.chat import ChatService
    monkeypatch.setattr(ChatService, "_personal_request", lambda self, *a, **k: False)
    owner, _ = make_node(tmp_path, "owner", worker=True)
    member, _ = make_node(tmp_path, "member")
    here, there = Scripted(SPLIT), Scripted("never asked")
    member.backends.resolve = lambda cfg=None: here
    owner.backends.resolve = lambda cfg=None: there
    member.orchestrator = None
    for state in (owner, member):
        state.config.update({"evidence.enabled": False, "compose.verify": False})
    sent: list[dict] = []
    real = member.nodes.dispatch_async

    async def spy(node_id, packet, *args, **kw):
        sent.append(json.loads(json.dumps(packet, default=str)))
        return await real(node_id, packet, *args, **kw)
    member.nodes.dispatch_async = spy
    try:
        join_circle(owner, member)
        yield member, here, there, sent
    finally:
        member.stop()
        owner.stop()


def travelled(sent):
    return "\n".join(json.dumps(p, ensure_ascii=False) for p in sent)


def test_the_person_sees_the_parts_and_only_they_travel(pair):
    member, here, there, sent = pair
    conv, mid, card = ask(member, REQUEST)
    assert [p["task"] for p in card["proposal"]["parts"]] == [p["task"] for p in SPLIT["parts"]]
    assert sent == [] and there.parts == []
    assert member.chat.answer_send(conv, mid, card["id"], True)
    done = finished(member, conv, mid)
    assert done["meta"]["executed"] == "distributed", done["meta"]
    assert done["content"] == here.final
    assert REQUEST in here.finals[0] and "0,035" in here.finals[0]
    swarm = done["meta"]["swarm"]
    assert swarm["final"]["by"] == "local_model"
    assert [p["needs"] for p in swarm["parts"]] == [[], [], [1, 2]]
    assert all(p["text"] and p["status"] == "completed" for p in swarm["parts"])
    # both computers worked, and the request itself never left
    assert {p["here"] for p in swarm["parts"]} == {True, False}
    assert sent and REQUEST not in travelled(sent)


def test_what_the_parts_leave_out_stays_here(pair):
    member, here, _there, sent = pair
    here.split = {"language": "Spanish", "decision": "split", "shared": "", "parts": [
        {"task": "Da un dato de la bombilla de sodio.", "needs": []},
        {"task": "Da un dato de la bombilla de xenón.", "needs": []}]}
    conv, mid, card = ask(member, f"{SECRET} Da un dato de la bombilla de sodio y la de xenón.")
    shown = json.dumps({**card, "destinations": []}, ensure_ascii=False)
    assert "Fabriluz" not in shown and "junio" not in shown
    member.chat.answer_send(conv, mid, card["id"], True)
    finished(member, conv, mid)
    assert sent and "Fabriluz" not in travelled(sent) and "junio" not in travelled(sent)


def test_the_corrected_parts_travel_and_nobody_asks_twice(pair):
    member, _here, _there, sent = pair
    conv, mid, card = ask(member, REQUEST)
    assert member.chat.answer_send(conv, mid, card["id"], True, {"parts": [
        {"part": 1, "task": "Explica cómo aísla el corcho negro."},
        {"part": 3, "task": "Recomienda un aislante."}], "shared": ""})
    done = finished(member, conv, mid)
    parts = done["meta"]["swarm"]["parts"]
    assert [(p["task"], p["needs"]) for p in parts] == [
        ("Explica cómo aísla el corcho negro.", []), ("Recomienda un aislante.", [1])]
    assert done["meta"]["swarm"]["router"]["edited"] is True
    assert "aísla la lana" not in travelled(sent)


@pytest.mark.parametrize("rows", [[], [{"part": 9, "task": "x"}], [{"part": 1, "task": " "}],
                                  [{"part": 1, "task": "a"}, {"part": 1, "task": "b"}]])
def test_a_correction_that_cannot_be_used_leaves_the_question_open(pair, rows):
    member, _here, _there, sent = pair
    conv, mid, card = ask(member, REQUEST)
    with pytest.raises(ValueError):
        member.chat.answer_send(conv, mid, card["id"], True, {"parts": rows, "shared": ""})
    assert message(member, conv, mid)["meta"]["status"] == "awaiting_send" and sent == []
    assert member.chat.answer_send(conv, mid, card["id"], False)
    assert finished(member, conv, mid)["meta"]["executed"] == "local" and sent == []


@pytest.mark.parametrize("mode", ["manual", "automatic"])
def test_what_the_model_calls_personal_stays_here_without_a_question(pair, mode):
    member, here, _there, sent = pair
    here.split = {"language": "Spanish", "decision": "personal", "shared": "", "parts": []}
    conv, mid, card = ask(member, REQUEST, supervision_mode=mode)
    done = finished(member, conv, mid)
    assert not card and sent == []
    assert done["meta"]["local_reason"] == understanding.PERSONAL


def test_automatic_sends_the_parts_without_asking(pair):
    member, _here, _there, sent = pair
    conv, mid, card = ask(member, REQUEST, supervision_mode="automatic")
    done = finished(member, conv, mid)
    assert not card and done["meta"]["executed"] == "distributed"
    assert sent and REQUEST not in travelled(sent)


def test_automatic_keeps_a_part_the_word_lists_recognise(pair):
    from swarmbly_app.engine.consent import PERSONAL
    member, here, _there, sent = pair
    here.split = {"language": "Spanish", "decision": "split", "shared": "", "parts": [
        {"task": "Da un consejo a mi hermana, que tiene cáncer.", "needs": []},
        {"task": "Explica cómo aísla la lana.", "needs": []}]}
    conv, mid, _card = ask(member, REQUEST, supervision_mode="automatic")
    done = finished(member, conv, mid)
    assert sent == [] and done["meta"]["local_reason"] == PERSONAL


def test_automatic_does_not_send_what_no_model_could_read(pair):
    from swarmbly_app.engine.consent import UNREAD
    member, here, _there, sent = pair
    here.split = "no sé"
    conv, mid, _card = ask(member, "For each word, give its plural:\n1. fox\n2. ox\n3. mouse",
                           supervision_mode="automatic")
    done = finished(member, conv, mid)
    assert sent == [] and done["meta"]["local_reason"] == UNREAD
    # in Manual the person reads it, so the older rules may still propose it
    conv, mid, card = ask(member, "For each word, give its plural:\n1. fox\n2. ox\n3. mouse")
    assert card and "proposal" not in card
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)


def test_a_whole_request_is_not_divided(pair):
    member, here, _there, sent = pair
    here.split = {"language": "Spanish", "decision": "whole", "shared": "", "parts": []}
    conv, mid, card = ask(member, REQUEST)
    done = finished(member, conv, mid)
    assert not card and sent == [] and done["meta"]["local_reason"] == understanding.WHOLE


def test_nobody_is_asked_to_read_when_nothing_could_leave(pair):
    member, here, _there, _sent = pair
    member.config.update({"privacy": {"tier": "LOCAL"}})
    conv, mid, _card = ask(member, REQUEST)
    finished(member, conv, mid)
    assert here.asked == []


# -- the last step ----------------------------------------------------------------------
PARTS = [("Capital de Perú", "Lima, 10 millones"), ("Capital de Kenia", "Nairobi, 4,4 millones")]


def final(text, parts=PARTS):
    model = Scripted(SPLIT, final=text)
    return understanding.final_answer("Dame las dos capitales", parts, [], [], "es", model, "m", 500)


def test_the_answer_is_written_from_the_results():
    text, report = final("Lima tiene 10 millones y Nairobi 4,4 millones.")
    assert report["by"] == "local_model" and text.startswith("Lima")


@pytest.mark.parametrize("text", ["Lima tiene 10 millones y Nairobi 4,4, y Quito 1978.",
                                  "Lima, 10 millones; Nairobi, 44 millones.",
                                  "Lima, 10 millones; Nairobi, 9 millones.",
                                  "Lima y Nairobi.", ""])
def test_a_final_answer_that_invents_or_loses_figures_is_not_used(text):
    answer, report = final(text)
    assert report["by"] == "joined" and "Lima, 10 millones" in answer and "4,4" in answer


def test_code_is_never_rewritten():
    code = [("Uno", "```python\nprint(1)\n```"), ("Dos", "```python\nprint(2)\n```")]
    answer, report = final("otra cosa", code)
    assert report["why"] == "the results hold code"
    assert "print(1)" in answer and "print(2)" in answer


def test_a_backend_without_the_new_options_still_reads(tmp_path):
    class Old:
        def stream_chat(self, messages, *, model, max_tokens, temperature):
            return GenerationResult(text=json.dumps(SPLIT), model=model)

    class Role:                      # roles.py passes any name to its backend
        def stream_chat(self, messages, **kw):
            return Old().stream_chat(messages, **kw)
    for stream in (Old(), Role()):
        assert understanding.Reader(stream, "m").read(REQUEST).decision == "split"


def test_without_a_model_the_older_rules_decide():
    assert understanding.Reader(None, "m").read(REQUEST) is None
    assert understanding.Reader(Scripted(SPLIT), "").read(REQUEST) is None


def test_a_final_answer_that_was_cut_off_is_not_used():
    model = Scripted(SPLIT, final="Lima tiene 10 millones y Nairobi 4,4 mill")
    model.finish = "length"
    answer, report = understanding.final_answer("Dame las dos", PARTS, [], [], "", model, "m", 4000)
    assert report["by"] == "joined" and "4,4 millones" in answer


def test_a_numbered_final_answer_is_fine():
    text, report = final("1. Lima: 10 millones\n2. Nairobi: 4.4 millones")
    assert report["by"] == "local_model", report


# -- what the independent review of 30 December 2026 found --------------------------------
@pytest.mark.parametrize("answer", ["personal", "unread"])
def test_automatic_does_not_search_what_the_model_keeps(pair, monkeypatch, answer):
    from swarmbly_app import web_search
    member, here, _there, sent = pair
    searched = []
    monkeypatch.setattr(web_search, "search", lambda *a, **k: searched.append(a) or [])
    member.config.update({"evidence.enabled": True})
    here.split = ({"language": "Spanish", "decision": "personal", "shared": "", "parts": []}
                  if answer == "personal" else "no sé")
    text = "Busca artículos y estudios sobre el despido de embarazadas en Fabriluz."
    conv, mid, card = ask(member, text, supervision_mode="automatic")
    done = finished(member, conv, mid)
    assert not card and sent == [] and searched == []
    assert not done["meta"].get("web_search")


def test_a_request_about_documents_or_pages_is_not_divided(pair):
    member, here, _there, sent = pair
    conv, mid, card = ask(member, f"Attached file `datos.csv`:\n\n```\na,b\n```\n\n{REQUEST}")
    finished(member, conv, mid)
    assert not card and sent == []
    for extra in ({"recipe": "documents"}, {"read_urls": ["https://example.org/a"]}):
        conv, mid, card = ask(member, REQUEST, **extra)
        finished(member, conv, mid)
        assert not card and sent == []
    here.split = {**SPLIT, "own_sources": True}
    conv, mid, card = ask(member, "Compara los métodos de mis dos informes de campo.")
    done = finished(member, conv, mid)
    assert not card and sent == []
    assert done["meta"]["local_reason"] == understanding.OWN_SOURCES


def test_automatic_reads_the_steps_of_a_team_too(pair):
    from swarmbly_app.teams import normalise_team
    member, here, _there, sent = pair
    team = normalise_team({"name": "T", "steps": [
        {"id": "s1", "name": "A", "role": "", "instruction": "Fabriluz cierra en junio: {request}"}]})
    real = here.stream_chat

    def stream(messages, **kw):
        here.split = {"language": "Spanish", "parts": [], "shared": "", "decision":
                      "personal" if "Fabriluz" in messages[-1]["content"] else "whole"}
        return real(messages, **{"model": "m", **kw})
    here.stream_chat = stream
    conv = member.chat.create_conversation(mode="lan")
    member.chat.send(conv["id"], REQUEST, mode="lan", run_async=False, team=team,
                     supervision_mode="automatic")
    assert sent == []
    assert member.chat.get_messages(conv["id"])[-1]["meta"]["executed"] == "local"


def test_the_whole_request_pasted_into_a_part_is_refused_on_the_card(pair):
    member, _here, _there, sent = pair
    conv, mid, card = ask(member, REQUEST)
    assert "request_text" not in card
    with pytest.raises(ValueError):
        member.chat.answer_send(conv, mid, card["id"], True, {
            "parts": [{"part": 1, "task": f"Haz esto: {REQUEST}"}], "shared": ""})
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert sent == []


def test_a_worker_that_leaves_after_the_yes_does_not_lose_the_answer(pair, monkeypatch):
    from swarmbly_app.p2p.node import PeerError
    member, here, _there, _sent = pair
    member.config.update({"model": {"model_name": ""}})     # as after a first launch

    async def gone(*_a, **_k):
        raise PeerError("E_DISCONNECTED", "gone")
    monkeypatch.setattr(member.nodes, "dispatch_async", gone)
    conv, mid, card = ask(member, REQUEST)
    member.chat.answer_send(conv, mid, card["id"], True)
    done = finished(member, conv, mid)
    assert done["meta"]["status"] == "done" and done["content"] == here.final
    assert all(p["here"] for p in done["meta"]["swarm"]["parts"])


# -- what Seb's two computers showed (0.11.0b1) ---------------------------------------------
def test_a_project_with_other_documents_does_not_stop_the_split(pair, monkeypatch):
    member, _here, _there, sent = pair
    passages = [{"text": "Los sinsontes de las islas comen semillas.", "title": "aves",
                 "source": "aves.md", "path": "aves.md", "score": 1.0,
                 "start": 0, "end": 40}]
    monkeypatch.setattr(member.chat, "retriever", lambda *a, **k: list(passages))
    monkeypatch.setattr(member.chat, "retrieval_active", lambda *a, **k: True)
    conv, mid, card = ask(member, REQUEST)
    assert card.get("proposal"), message(member, conv, mid)["meta"]
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    # documents about the question itself keep it here, and the answer says why
    passages[0]["text"] = "Ensayo: el corcho y la lana para aislar el techo."
    conv, mid, card = ask(member, REQUEST)
    done = finished(member, conv, mid)
    assert not card and sent == []
    assert done["meta"].get("local_reason") == understanding.OWN_SOURCES, done


LINKED = {"language": "es", "own_sources": False, "decision": "split", "programs": True,
          "shared": "CSV con cabecera.", "parts": [
              {"task": "Escribe un script que rellene los huecos.", "gives": "limpio.csv", "needs": []},
              {"task": "Escribe un script que ordene la tabla.", "gives": "orden.csv", "needs": [1]}]}


def test_linked_programs_travel_with_the_files_that_join_them(pair):
    member, here, there, sent = pair
    here.split = LINKED
    real = {id(m): m.stream_chat for m in (here, there)}
    for model in (here, there):
        def stream(messages, _real=real[id(model)], **kw):
            got = _real(messages, **kw)
            if "INPUT ← limpio.csv" in messages[-1]["content"]:
                got.text = "```python\nleer('limpio.csv'); escribir('orden.csv')\n```"
            elif "OUTPUT → limpio.csv" in messages[-1]["content"]:
                got.text = "```markdown\nAsí:\n```python\nescribir('limpio.csv')\n```\n```"
            return got
        model.stream_chat = stream
    conv, mid, card = ask(member, REQUEST)
    assert card["proposal"]["parts"][0]["gives"] == "limpio.csv"
    member.chat.answer_send(conv, mid, card["id"], True)
    done = finished(member, conv, mid)
    parts = done["meta"]["swarm"]["parts"]
    assert [(p["reads"], p["gives"], p["unlinked"]) for p in parts] == [
        ([], "limpio.csv", []), (["limpio.csv"], "", [])]
    # the file name is enough: nobody waits for, or receives, the other program
    assert {p["here"] for p in parts} == {True, False}
    assert all(not packet.get("predecessors") for packet in sent)
    assert "```markdown" not in done["content"]


def test_a_program_that_does_not_name_its_files_is_asked_again_and_marked(pair):
    member, here, _there, _sent = pair
    here.split = LINKED                         # both models answer without the names
    conv, mid, card = ask(member, REQUEST)
    member.chat.answer_send(conv, mid, card["id"], True)
    swarm = finished(member, conv, mid)["meta"]["swarm"]
    assert swarm["parts"][1]["unlinked"] == ["limpio.csv"]
    assert swarm["rejected_quality"] >= 1


def test_the_parts_do_not_wait_for_a_second_copy(pair):
    import time
    member, _here, there, _sent = pair
    member.config.update({"swarm": {"k_min": 2, "k_max": 8, "part_wait_s": 1}})
    real = there.stream_chat

    def slow(messages, **kw):
        time.sleep(6)
        return real(messages, **kw)
    there.stream_chat = slow
    conv, mid, card = ask(member, REQUEST)
    begun = time.monotonic()
    member.chat.answer_send(conv, mid, card["id"], True)
    done = finished(member, conv, mid)
    assert time.monotonic() - begun < 5.5, done["meta"]["swarm"]["attempts"]
    assert len(done["meta"]["swarm"]["parts"]) == 3


@pytest.mark.parametrize("installed, ram, chosen, expected", [
    (["qwen2.5:7b", "qwen3.5:9b"], 64, "", "qwen3.5:9b"),
    (["qwen2.5:7b", "qwen3.5:9b"], 16, "", "qwen2.5:7b"),
    (["qwen2.5:7b"], 64, "", "qwen2.5:7b"), (["qwen2.5:7b", "x"], 64, "x", "x")])
def test_the_measured_model_reads_when_it_is_there_and_fits(installed, ram, chosen, expected):
    class Listing:
        def list_models(self):
            return installed
    assert understanding.reader_model(chosen, "qwen2.5:7b", Listing(), ram) == expected


# -- facts for each part (0.11.0b4) --------------------------------------------------------
def wikidata(calls):
    """A tiny Wikidata: one country, its population twice, its capital."""
    def row(value, rank="normal", **qualifiers):
        kind = "wikibase-item" if "id" in value else "quantity"
        return {"rank": rank, "mainsnak": {"snaktype": "value", "datatype": kind,
                                           "datavalue": {"value": value}},
                "qualifiers": {k: [{"datavalue": {"value": {"time": v}}}]
                               for k, v in qualifiers.items()}}
    country = {"labels": {"es": {"value": "Kenia"}}, "claims": {
        "P1082": [row({"amount": "+48000000", "unit": "1"}, "preferred", P585="+2017-00-00"),
                  row({"amount": "+56000000", "unit": "1"}, P585="+2024-00-00")],
        "P6343": [row({"amount": "+38000000", "unit": "1"}, P585="+2022-00-00")],
        "P36": [row({"id": "Q9"}, P582="+1905-00-00"), row({"id": "Q3870"})]}}
    names = {"P1082": ("población", ["habitantes"]), "P6343": ("población rural", []),
             "P36": ("capital", []), "Q3870": ("Nairobi", [])}

    def fetch(url, _timeout, _agent):
        from urllib.parse import parse_qs, urlsplit

        from swarmbly_app import egress
        egress.record_public_query(url, provider="www.wikidata.org")
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        calls.append(q)
        if q["action"] == "wbsearchentities":
            body = {"search": [{"id": "Q114"}] if q["search"] == "Kenia" else []}
        elif "claims" in q["props"]:
            body = {"entities": {"Q114": country}}
        else:
            body = {"entities": {i: {"labels": {"es": {"value": names[i][0]}},
                                     "aliases": {"es": [{"value": a} for a in names[i][1]]}}
                                 for i in q["ids"].split("|")}}
        egress.learn_public(json.dumps({**body, "ids": [{"id": i} for i in names]}))
        return body
    return fetch


FACTS = {"language": "es", "own_sources": False, "decision": "split", "programs": False,
         "shared": "", "parts": [
             {"task": "Indica la capital y la población de Kenia.", "about": "Kenia",
              "gives": "kenia.txt", "needs": []},
             {"task": "Explica cómo aísla la lana.", "about": "", "gives": "", "needs": []}]}


def test_the_newest_statement_is_taken_and_only_what_is_asked():
    from types import SimpleNamespace

    from swarmbly_app.engine import factsheet
    part = SimpleNamespace(about="Kenia", task=FACTS["parts"][0]["task"])
    sheets, report = factsheet.gather(SimpleNamespace(parts=[part]), "es", fetch=wikidata([]))
    assert sheets[1].lines() == ["capital: Nairobi", "población: 56000000 (2024)"]
    assert report["used"] == 1 and report["sources"][0]["url"].endswith("/Q114")


def test_no_network_leaves_the_parts_without_facts():
    from types import SimpleNamespace

    from swarmbly_app.engine import factsheet

    def broken(*_a):
        raise OSError("offline")
    part = SimpleNamespace(about="Kenia", task="capital de Kenia")
    sheets, report = factsheet.gather(SimpleNamespace(parts=[part]), "es", fetch=broken)
    assert sheets == {} and report["errors"] == ["OSError"]


def test_a_fact_is_shown_first_travels_with_its_part_and_wins(pair, monkeypatch):
    from swarmbly_app.engine import factsheet
    member, here, _there, sent = pair
    calls: list[dict] = []
    monkeypatch.setattr(factsheet, "_http_get_json", wikidata(calls))
    member.config.update({"evidence.enabled": True})
    here.split, here.final = FACTS, "Nairobi, 56000000 habitantes (2024)."
    conv, mid, card = ask(member, REQUEST)
    assert card["lookups"] == ["Kenia"] and calls == []     # nothing before the yes
    member.chat.answer_send(conv, mid, card["id"], True)
    done = finished(member, conv, mid)
    swarm = done["meta"]["swarm"]
    assert calls[0]["search"] == "Kenia"
    assert swarm["parts"][0]["source"]["facts"][1] == {
        "label": "población", "value": "56000000", "date": "2024"}
    assert swarm["parts"][1]["source"] is None
    assert "Kenia — población: 56000000 (2024) [Wikidata]" in here.finals[0]
    assert done["content"] == here.final
    worked = here.parts + _there.parts
    assert any("- población: 56000000 (2024)" in p for p in worked)
    assert not any("kenia.txt" in p for p in worked)


def test_a_no_also_covers_the_lookup(pair, monkeypatch):
    from swarmbly_app.engine import factsheet
    member, here, _there, sent = pair
    calls: list[dict] = []
    monkeypatch.setattr(factsheet, "_http_get_json", wikidata(calls))
    member.config.update({"evidence.enabled": True})
    here.split = FACTS
    conv, mid, card = ask(member, REQUEST)
    member.chat.answer_send(conv, mid, card["id"], False)
    finished(member, conv, mid)
    assert calls == [] and sent == []


def test_figures_without_a_source_are_marked():
    assert final("Lima tiene 10 millones y Nairobi 4,4 millones.")[1]["unsourced"] is True
    model = Scripted(SPLIT, final="Lima tiene 10 millones.")
    _text, report = understanding.final_answer(
        "Capital de Perú", PARTS, ["Perú — población: 10 (2024)"], [], "es", model, "m", 500)
    assert report["by"] == "local_model" and report["unsourced"] is False


@pytest.mark.parametrize("text", ["Perú: 34,2 millones.", "Perú: 34 millones.", "秘鲁人口3416万。",
                                  "Perú: 34.157.732 habitantes.", "Perú: 34 157 732 habitantes."])
def test_a_fact_may_be_written_rounded(text):
    model = Scripted(SPLIT, final=text)
    _text, report = understanding.final_answer(
        "Perú", PARTS, ["Perú — población: 34157732 (2025)"], [], "es", model, "m", 500)
    assert report == {"by": "local_model", "why": "", "unsourced": False}


def test_another_figure_is_not_a_rounding_and_the_facts_are_listed():
    model = Scripted(SPLIT, final="Perú: 35 millones.")
    text, report = understanding.final_answer(
        "Perú", PARTS, ["Perú — población: 34157732 (2025)"], [], "es", model, "m", 500)
    assert report["by"] == "joined" and text.endswith("- Perú — población: 34157732 (2025)")
