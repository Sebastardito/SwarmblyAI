"""Regressions from Seb's chat review of 7 December 2026.

Reasoning model with no answer, code lines flagged as unsupported claims,
unrelated document passages in a code conversation, a country removed from a
public search, instruction words in the search, a "10 species" table with
three names repeated.  All material is fictitious.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from swarmbly_app import chat as chat_mod
from swarmbly_app import compose, tables, test_hosts
from swarmbly_app.inference import thinking
from swarmbly_app.inference.base import BackendError
from swarmbly_app.inference.ollama import OllamaBackend
from swarmbly_app.web_search import propose_query_details, public_place_terms

ROOT = Path(__file__).resolve().parent.parent


# --- reasoning models ---------------------------------------------------------

def test_inline_think_tags_are_split_even_across_chunks():
    sp = thinking.ThinkSplitter()
    parts = [sp.feed(c) for c in ["Hola <thi", "nk>pienso en", " algo</th", "ink> respuesta"]]
    parts.append(sp.flush())
    answer = "".join(a for a, _ in parts)
    thought = "".join(t for _, t in parts)
    assert answer == "Hola  respuesta"
    assert thought == "pienso en algo"


def _ollama(monkeypatch, lines, thinks=True):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        body = "\n".join(json.dumps(x) for x in lines) + "\n"
        return httpx.Response(200, text=body)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(test_hosts, "httpx_client",
                        lambda **kw: httpx.Client(transport=transport, **kw))
    monkeypatch.setattr("swarmbly_app.egress.check_call", lambda *a, **k: None)
    backend = OllamaBackend(url="http://127.0.0.1:11434")
    monkeypatch.setattr(backend, "remote_host", lambda model: "")
    monkeypatch.setattr(backend, "_model_thinks", lambda model: thinks)
    return backend, seen


def test_thinking_goes_to_the_sink_and_the_answer_stays_clean(monkeypatch):
    backend, seen = _ollama(monkeypatch, [
        {"message": {"thinking": "Primero, "}},
        {"message": {"thinking": "reviso."}},
        {"message": {"content": "La respuesta."}},
        {"done": True, "done_reason": "stop", "eval_count": 40},
    ])
    got: list[str] = []
    token = thinking.set_sink(got.append)
    try:
        result = backend.stream_chat([{"role": "user", "content": "x"}],
                                     model="pensador:9b", max_tokens=512)
    finally:
        thinking.reset_sink(token)
    assert result.text == "La respuesta."
    assert "".join(got) == "Primero, reviso."
    assert result.meta["thinking_chars"] == len("Primero, reviso.")
    # the reasoning gets its own budget on top of the answer's
    assert seen["payload"]["options"]["num_predict"] == 512 + thinking.THINK_BUDGET_TOKENS


def test_a_model_that_only_thinks_is_reported_not_returned_empty(monkeypatch):
    backend, _ = _ollama(monkeypatch, [
        {"message": {"thinking": "pienso y pienso"}},
        {"done": True, "done_reason": "length", "eval_count": 2048},
    ])
    with pytest.raises(BackendError, match="thinking_exhausted"):
        backend.stream_chat([{"role": "user", "content": "x"}], model="pensador:9b")
    assert "razonando" in thinking.exhausted_message("es")


def test_a_model_without_thinking_keeps_the_answer_budget(monkeypatch):
    backend, seen = _ollama(monkeypatch, [
        {"message": {"content": "Hola."}}, {"done": True, "done_reason": "stop"}], thinks=False)
    result = backend.stream_chat([{"role": "user", "content": "x"}], model="qwen2.5:7b", max_tokens=300)
    assert result.text == "Hola." and seen["payload"]["options"]["num_predict"] == 300


def test_an_empty_answer_is_never_shown_as_an_empty_message():
    assert "no escribió" in chat_mod._empty_answer_note("es", "length")
    assert "length limit" in chat_mod._empty_answer_note("en", "length")


def test_the_chat_view_shows_the_reasoning():
    js = (ROOT / "swarmbly_app" / "web" / "js" / "chat.js").read_text(encoding="utf-8")
    assert '"chat.thinking"' in js and "details.reasoning" in js and "meta.thinking" in js
    for lang in ("es", "en"):
        data = json.loads((ROOT / "swarmbly_app" / "web" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        assert data["chat"]["reasoning"] and data["chat"]["reasoningLive"]


# --- citations and documents --------------------------------------------------

CODE_ANSWER = """Aquí tienes un ejemplo en Python para contar los días entre dos fechas dadas.

```python
inicio = input("Ingresa la primera fecha (formato AAAA-MM-DD): ")
print("Formato de fecha incorrecto. Usa el formato AAAA-MM-DD por favor.")
```

Este código pide las dos fechas, las convierte y calcula la diferencia en días."""


def test_code_lines_are_not_citation_claims():
    out = chat_mod._check_citations(CODE_ANSWER, [{"label": "D1 p1", "text": "nada que ver"}], [], None)
    assert not any("input(" in s or "print(" in s for s in out["unsupported"])
    assert out["sentences"] == 2


def test_a_request_for_code_or_about_the_code_just_written_skips_the_documents():
    assert chat_mod._general_task("Dame un ejemplo de código en python para contar días", [])
    history = [{"role": "user", "content": "hazme un script"},
               {"role": "assistant", "content": "```python\nprint(1)\n```"},
               {"role": "user", "content": "Escribe un instructivo de uso del script"}]
    assert chat_mod._general_task(history[-1]["content"], history)
    assert not chat_mod._general_task("¿Qué script usan mis notas de campo?", [])
    assert not chat_mod._general_task("¿Cuándo se cosecha el lote AB1?", [])


def test_only_passages_that_share_the_topic_are_kept():
    question = "lista de especies de mamíferos en peligro crítico en Ecuador y sus políticas de conservación"
    sources = [
        {"label": "D1 p1", "text": "Affiliation: Escuela de Biología, Quito, Ecuador."},
        {"label": "D1 p2", "text": "Los mamíferos en peligro crítico del país incluyen el mono araña."},
    ]
    kept = compose.relevant_sources(question, sources)
    assert [s["label"] for s in kept] == ["D1 p2"]
    # a code the question names is enough on its own
    assert compose.relevant_sources("¿cuándo se cosecha AB1?", [{"text": "El lote AB1 se cosechó."}])


# --- public search query ------------------------------------------------------

def test_countries_stay_in_the_public_query_and_instructions_do_not():
    q = ("Intentemos otra vez, crea una lista de 10 especies de mamíferos y aves en peligro crítico "
         "de extinción en Ecuador. Haz una tabla. Refiérete a fuentes públicas y actualizadas.")
    d = propose_query_details(q)
    words = d["query"].lower().split()
    assert "ecuador" in words and "Ecuador" not in d["removed"]
    for junk in ("intentemos", "vez", "refiérete", "fuentes", "actualizadas", "crea"):
        assert junk not in words
    assert public_place_terms("Viaje a Costa Rica y Estados Unidos") == ["Costa Rica", "Estados Unidos"]


def test_a_place_marked_private_is_still_removed():
    d = propose_query_details("¿Qué se sabe de los cultivos de Ecuador?", private=["Ecuador"])
    assert "ecuador" not in d["query"].lower()


# --- items and repeated rows --------------------------------------------------

def test_a_list_of_species_is_counted_and_repeated_rows_are_removed():
    inv = compose.inventory("Crea una lista de 10 especies en una tabla")
    assert inv["items"] == {"n": 10, "noun": "especies"}
    table = ("| Especie | Estado |\n|---|---|\n| **Mono Uno** | CR |\n| Ave Dos | CR |\n"
             "| Mono uno | CR |\n| ave dos | CR |")
    text, info = tables.drop_repeated_rows(table)
    assert info == {"removed": 2, "kept": 2}
    assert compose.check(text, inv)["items"] == {"want": 10, "got": 2, "ok": False}
    note = chat_mod._repeated_rows_note(info, 10, "es")
    assert "2 filas repetidas" in note and "de las 10 pedidas" in note


def test_questions_about_documents_keep_their_passages_but_public_sources_do_not_count():
    cue = chat_mod._DOCUMENT_CUE
    assert cue.search("Resume las tres recomendaciones del acta")
    assert cue.search("¿Qué dicen las notas de campo?")
    assert not cue.search("Refiérete a fuentes públicas y actualizadas")
    assert not cue.search("Use public sources only")
