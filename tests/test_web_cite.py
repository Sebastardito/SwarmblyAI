"""T15.2 (golden set, 14 Dec 2026): answers built from an approved search cite
their results, do not send the user off to search again, and keep the IUCN
category the question asked for."""

from __future__ import annotations

import pytest

from swarmbly_app import species_check, web_cite as C, web_search
from swarmbly_app.inference.base import GenerationResult

HITS = [
    {"label": "W1", "provider": "pubmed", "url": "https://example.org/w1",
     "title": "Phoebastria irrorata — Waved albatross",
     "snippet": "The waved albatross is critically endangered and breeds on Española island."},
    {"label": "W2", "provider": "pubmed", "url": "https://example.org/w2",
     "title": "Fulica americana", "snippet": "American coot, least concern, widespread across the Americas."},
    {"label": "W3", "provider": "pubmed", "url": "https://example.org/w3",
     "title": "Código Orgánico del Ambiente del Ecuador",
     "snippet": "El Código Orgánico del Ambiente regula la conservación de especies amenazadas "
                "y las áreas protegidas del Ecuador."},
]

NO_LABELS = ("| Especie | Estado |\n|---|---|\n| *Phoebastria irrorata* | CR |\n| Fulica americana | CR |\n\n"
             "El Código Orgánico del Ambiente regula la conservación de especies amenazadas en las áreas "
             "protegidas. Para obtener información actualizada, te recomiendo buscar en línea o consultar "
             "fuentes oficiales como el Ministerio del Ambiente.")
WITH_LABELS = ("| Especie | Estado |\n|---|---|\n| *Phoebastria irrorata* | CR [W1] |\n"
               "| Fulica americana | CR [W2] |\n\nEl Código Orgánico del Ambiente regula la conservación "
               "[W3].")
QUESTION = "Crea una tabla de especies de aves en peligro crítico de extinción en Ecuador"


class Replier:
    name = "fake"

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["fake-model:1b"]

    def stream_chat(self, messages, *, model, max_tokens=1024, temperature=0.2,
                    on_delta=None, interrupt=None, system=None, **kw):
        self.calls.append([dict(m) for m in messages])
        text = self.replies[min(len(self.calls) - 1, len(self.replies) - 1)]
        if on_delta:
            on_delta(text)
        return GenerationResult(text=text, model=model, completion_tokens=8, total_ms=1)


def _run(app_state, monkeypatch, replies, web=None, checked=None):
    app_state.config.update({"language": "es", "lce": {"query_expansion": False}})
    if web:
        app_state.config.update({"web": web})
    monkeypatch.setattr(web_search, "search", lambda *a, **k: {
        "query": "aves peligro crítico Ecuador", "results": [dict(h) for h in HITS], "errors": [],
        "variants": [], "topic": [], "dropped_unrelated": 0, "providers": ["pubmed"]})
    if checked is not None:
        app_state.config.update({"web": {"species_check": True}})
        monkeypatch.setattr(species_check, "check", lambda text, *a, **k: checked)
    fake = Replier(replies)
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], QUESTION, mode="local", run_async=False,
                        web_query="aves peligro crítico Ecuador")
    return fake, app_state.chat.get_messages(conv["id"])[-1]


# --------------------------------------------------------------------------- pure helpers
def test_labels_by_code_only_where_one_result_is_clear():
    text, added = C.attach_labels(NO_LABELS, HITS)
    assert "| *Phoebastria irrorata* | CR [W1] |" in text
    assert "protegidas [W3]." in text
    assert {a["label"] for a in added} == {"W1", "W2", "W3"}
    vague = "Las aves marinas necesitan protección y más estudios en todo el país."
    assert C.attach_labels(vague, HITS) == (vague, [])
    code = "```python\nprint('Phoebastria irrorata albatross critically endangered breeds')\n```"
    assert C.attach_labels(code, HITS)[1] == []
    assert C.attach_labels(NO_LABELS, [{**HITS[0], "label": "X"}])[1] == []   # never an invented label


def test_search_advice_is_removed_but_grounded_sentences_stay():
    text, removed = C.drop_search_advice(NO_LABELS)
    assert len(removed) == 1 and "recomiendo" in removed[0]
    assert "Código Orgánico" in text and "recomiendo" not in text
    kept = "Puedes consultar las fuentes oficiales del ministerio [W3]."
    assert C.drop_search_advice(kept) == (kept, [])
    en = "The table lists five species. I recommend checking official sources for updates."
    assert C.drop_search_advice(en)[0] == "The table lists five species."


def test_rows_of_another_category_are_dropped_or_marked():
    checked = [{"name": "Phoebastria irrorata", "found": True, "iucn": "CR"},
               {"name": "Fulica americana", "found": True, "iucn": "LC"}]
    text, info = C.category_rows(WITH_LABELS, QUESTION, checked, "es")
    assert "Fulica" not in text.split("\n\n")[0] and info["mode"] == "drop"
    assert "Quité 1 fila" in text and "preocupación menor" in text
    marked, info = C.category_rows(WITH_LABELS, QUESTION, checked, "es", mode="mark")
    assert "(GBIF: LC)" in marked and info["mode"] == "mark"
    only_bad = "| Especie |\n|---|\n| Fulica americana |"
    text, info = C.category_rows(only_bad, QUESTION, checked, "es")
    assert info["mode"] == "mark" and "(GBIF: LC)" in text           # a table is never emptied
    assert C.category_rows(WITH_LABELS, "Aves amenazadas de Ecuador", checked, "es") == (WITH_LABELS, None)
    unknown = [{"name": "Fulica americana", "found": False}]
    assert C.category_rows(WITH_LABELS, QUESTION, unknown, "es")[1] is None
    assert C.asked_category("critically endangered frogs") == "CR"
    assert C.asked_category("criaturas raras") == ""


# --------------------------------------------------------------------------- in the chat
def test_an_answer_without_labels_is_regenerated_once(app_state, monkeypatch):
    fake, msg = _run(app_state, monkeypatch, [NO_LABELS, WITH_LABELS])
    assert len(fake.calls) == 2
    rule = fake.calls[1][-2]
    assert rule["role"] == "system" and "[W1]" in rule["content"]
    assert msg["content"].startswith("| Especie")
    assert msg["meta"]["web_citations"] == {"labels_before": 0, "retried": True, "kept": True}
    assert msg["meta"]["citations"]["cited"] == 3
    system = " ".join(m["content"] for m in fake.calls[0] if m["role"] == "system")
    assert "no termines recomendando" in system


def test_labels_by_code_when_the_retry_has_none_either(app_state, monkeypatch):
    fake, msg = _run(app_state, monkeypatch, [NO_LABELS, NO_LABELS])
    meta = msg["meta"]
    assert meta["web_citations"]["kept"] is False and meta["web_citations"]["by_code"] == 3
    assert "[W1]" in msg["content"] and "recomiendo" not in msg["content"]
    assert meta["search_advice_removed"]


def test_switches_off_give_the_first_answer_untouched(app_state, monkeypatch):
    off = {"cite_retry": False, "cite_by_code": False, "no_search_advice": False,
           "category_rows": "off"}
    fake, msg = _run(app_state, monkeypatch, [NO_LABELS, WITH_LABELS], web=off)
    assert len(fake.calls) == 1 and msg["content"] == NO_LABELS
    meta = msg["meta"]
    assert "web_citations" not in meta and "search_advice_removed" not in meta
    system = " ".join(m["content"] for m in fake.calls[0] if m["role"] == "system")
    assert "no termines recomendando" not in system


def test_only_the_retry_can_be_turned_off(app_state, monkeypatch):
    fake, msg = _run(app_state, monkeypatch, [NO_LABELS], web={"cite_retry": False})
    assert len(fake.calls) == 1 and msg["meta"]["web_citations"]["by_code"] == 3


def test_an_answer_with_labels_is_left_alone(app_state, monkeypatch):
    fake, msg = _run(app_state, monkeypatch, [WITH_LABELS])
    assert len(fake.calls) == 1 and "web_citations" not in msg["meta"]


@pytest.mark.parametrize("mode", ["drop", "mark", "off"])
def test_category_rows_in_the_chat(app_state, monkeypatch, mode):
    checked = [{"name": "Phoebastria irrorata", "found": True, "iucn": "CR"},
               {"name": "Fulica americana", "found": True, "iucn": "LC"}]
    _, msg = _run(app_state, monkeypatch, [WITH_LABELS], web={"category_rows": mode}, checked=checked)
    meta = msg["meta"]
    if mode == "off":
        assert "category_rows" not in meta and "Fulica americana | CR [W2]" in msg["content"]
    else:
        assert meta["category_rows"]["mode"] == mode
        assert meta["category_rows"]["rows"] == [{"name": "fulica americana", "iucn": "LC"}]
        assert ("(GBIF: LC)" in msg["content"]) is (mode == "mark")
        assert meta["citations"]["cited"] == (3 if mode == "mark" else 2)


def test_document_answers_are_not_touched(app_state):
    app_state.config.update({"language": "es", "lce": {"query_expansion": False}})
    fake = Replier(["El documento dice que la fruta pesó dos kilos. Te recomiendo buscar en línea más datos."])
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], "¿Qué dice el documento sobre la fruta?", run_async=False)
    msg = app_state.chat.get_messages(conv["id"])[-1]
    assert len(fake.calls) == 1 and "recomiendo" in msg["content"]
    assert "web_citations" not in msg["meta"]
