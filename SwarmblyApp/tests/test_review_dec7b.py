"""Second chat review of 7 December 2026 (searches about Canada).

Context window, the Reasoning switch, an approved search keeping the chosen
model, an English version of a public query, results and passages about
another country, a table written twice.  Fictitious material."""
from __future__ import annotations

import json

import httpx

from swarmbly_app import tables, test_hosts, web_search
from swarmbly_app.inference import thinking
from swarmbly_app.inference.ollama import OllamaBackend

Q = ("Crea una lista de 10 especies de mamíferos y aves en peligro critico de extinción en Canada. "
     "Haz una tabla. Refiérete a fuentes publicas y actualizadas, haz búsquedas en internet.")


def _backend(monkeypatch, thinks):
    seen = {}

    def handler(request):
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, text=json.dumps({"message": {"content": "ok"}}) + "\n"
                              + json.dumps({"done": True, "done_reason": "stop",
                                            "prompt_eval_count": 50}) + "\n")
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(test_hosts, "httpx_client",
                        lambda **kw: httpx.Client(transport=transport, **kw))
    monkeypatch.setattr("swarmbly_app.egress.check_call", lambda *a, **k: None)
    b = OllamaBackend(url="http://127.0.0.1:11434")
    monkeypatch.setattr(b, "remote_host", lambda m: "")
    monkeypatch.setattr(b, "_model_thinks", lambda m: thinks)
    return b, seen


def test_every_call_asks_for_a_context_window(monkeypatch):
    thinking._LAST_CTX.clear()
    b, seen = _backend(monkeypatch, False)
    b.stream_chat([{"role": "user", "content": "x" * 30000}], model="m", max_tokens=1024)
    ctx = seen["payload"]["options"]["num_ctx"]
    assert ctx >= 10000 + 1024 and ctx % 4096 == 0
    # a shorter prompt keeps the same window (Ollama reloads a model when it changes)
    b.stream_chat([{"role": "user", "content": "hola"}], model="m", max_tokens=1024)
    assert seen["payload"]["options"]["num_ctx"] == ctx
    thinking.configure({"context_min": 8192, "context_max": 8192})
    thinking._LAST_CTX.clear()
    b.stream_chat([{"role": "user", "content": "x" * 90000}], model="m2", max_tokens=1024)
    assert seen["payload"]["options"]["num_ctx"] == 8192
    thinking.configure({"context_min": 8192, "context_max": 32768})


def test_the_reasoning_switch(monkeypatch):
    b, seen = _backend(monkeypatch, True)
    token = thinking.set_mode(False)
    try:
        b.stream_chat([{"role": "user", "content": "x"}], model="r", max_tokens=1024)
    finally:
        thinking.reset_mode(token)
    assert seen["payload"]["think"] is False
    assert seen["payload"]["options"]["num_predict"] == 1024      # no reasoning budget
    token = thinking.set_mode(True)
    try:
        b.stream_chat([{"role": "user", "content": "x"}], model="r", max_tokens=1024)
        assert seen["payload"]["think"] is True
        # a short helper call (keywords, checks) never reasons
        b.stream_chat([{"role": "user", "content": "x"}], model="r", max_tokens=90)
        assert seen["payload"]["think"] is False
    finally:
        thinking.reset_mode(token)
    # a model that cannot reason is not sent "think" from the switch
    b2, seen2 = _backend(monkeypatch, False)
    token = thinking.set_mode(True)
    try:
        b2.stream_chat([{"role": "user", "content": "x"}], model="plain", max_tokens=1024)
    finally:
        thinking.reset_mode(token)
    assert "think" not in seen2["payload"]


def test_retry_passes_the_previous_model_and_mode(fake_chat, monkeypatch):
    chat, _ = fake_chat
    conv = chat.create_conversation(mode="local")
    chat.send(conv["id"], "¿Qué es un sinsonte?", mode="local", model="grande:27b", run_async=False)
    answer = chat.get_messages(conv["id"])[-1]
    seen = {}
    monkeypatch.setattr(chat, "send", lambda *a, **kw: seen.update(kw) or ({}, {}))
    chat.retry(conv["id"], answer["id"], allow_public=True, web_query="sinsonte", think=False)
    assert seen["model"] == "grande:27b" and seen["mode"] == "local" and seen["think"] is False


def test_a_public_query_gets_an_english_version():
    d = web_search.propose_query_details(Q, "critically endangered mammals, endangered birds, "
                                            "Canada, conservation policies")
    assert "Canada" in d["query"]
    assert d["query_alt"].startswith("critically endangered mammals")
    assert "Canada" in d["query_alt"]
    # nothing in English when the guard removed something private
    d = web_search.propose_query_details("¿Qué dice mi informe de la finca Rincón Alto?",
                                         "farm report, Rincon Alto")
    assert "query_alt" not in d


def test_both_versions_are_searched(monkeypatch):
    asked = []

    def fake_wiki(q, lang, fetch, timeout):
        asked.append(q)
        return [{"title": f"Species at risk in Canada ({q[:8]}) {i}", "snippet": "Canada list",
                 "url": f"https://x/{len(asked)}/{i}", "provider": "wikipedia-en"}
                for i in range(6)]
    monkeypatch.setattr(web_search, "_wikipedia", fake_wiki)
    found = web_search.search("especies peligro Canada | endangered species Canada",
                              {"providers": ["wikipedia"]}, lang="es")
    assert any("endangered" in q for q in asked) and any("especies" in q for q in asked)
    # results of both versions reach the answer, taken in turns
    assert any("(endanger" in h["title"] for h in found["results"])
    assert any("(endanger" not in h["title"] for h in found["results"])
    assert [h["label"] for h in found["results"]] == [f"W{i}" for i in range(1, len(found["results"]) + 1)]


def test_results_and_passages_about_another_country_are_left_out():
    found = {"results": [
        {"title": "Species at Risk Act", "snippet": "Canadá protege", "url": "a", "label": "W1"},
        {"title": "Listado de vertebrados argentinos", "snippet": "Argentina", "url": "b", "label": "W2"}]}
    web_search.drop_other_places(found, Q)
    assert [h["url"] for h in found["results"]] == ["a"] and found["dropped_other_place"] == 1
    kept = web_search.passages_for_place(Q, [{"text": "Lista Roja de las Aves del Ecuador"},
                                             {"text": "Sin país nombrado"}])
    assert kept == [{"text": "Sin país nombrado"}]
    found = {"results": [{"title": "Canada", "snippet": "", "url": "c", "label": "W1"}]}
    web_search.mark_missing(found, "especies de Canadá")
    assert "missing" not in found["results"][0]


def test_a_table_written_twice_is_shown_once():
    text = ("### Lista\n\n| Especie | Estado |\n|---|---|\n| Uno | CR |\n\n"
            "### Tabla\n\n| Especie | Estado |\n|---|---|\n| Uno | CR |\n\nFin")
    out, info = tables.drop_repeated_rows(text)
    assert out.count("| Uno |") == 1 and "### Tabla" not in out and out.rstrip().endswith("Fin")
    assert info == {"removed": 1, "kept": 1}


def test_place_names_are_matched_sensibly():
    asked = "Especies en peligro de Estados Unidos y Alemania"
    found = {"results": [
        {"title": "Endangered species of the United States", "snippet": "", "url": "a", "label": "W1"},
        {"title": "Germany's red list", "snippet": "", "url": "b", "label": "W2"},
        {"title": "Inbreeding in island birds", "snippet": "Journal of Fictitious Birds", "url": "c",
         "label": "W3"},
        {"title": "Fauna de México", "snippet": "", "url": "d", "label": "W4"}]}
    web_search.drop_other_places(found, asked)
    assert [h["url"] for h in found["results"]] == ["a", "b", "c"]
    assert found["results"][2]["missing"]                   # kept, with a note
    # continents, sub-regions and words that are also country names
    canada = {"results": [
        {"title": "Birds of North America", "snippet": "", "url": "e", "label": "W1"},
        {"title": "Wild turkey", "snippet": "", "url": "f", "label": "W2"}]}
    web_search.drop_other_places(canada, "Aves de Canadá")
    assert [h["url"] for h in canada["results"]] == ["e", "f"]
    kept = web_search.passages_for_place("Aves del Ecuador", [{"text": "Pinzones de Galápagos"}])
    assert kept == [{"text": "Pinzones de Galápagos"}]
    kept = web_search.passages_for_place("Aves de Galápagos", [{"text": "Aves del Ecuador"}])
    assert kept == [{"text": "Aves del Ecuador"}]
    # a question about a whole continent filters nothing
    eu = {"results": [{"title": "Birds of France", "snippet": "", "url": "g", "label": "W1"}]}
    web_search.drop_other_places(eu, "Aves de Europa")
    assert eu["results"] and "dropped_other_place" not in eu
