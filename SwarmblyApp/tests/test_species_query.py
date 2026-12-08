"""Lists of species from GBIF, pages that refuse the reader, sources that do
not help (chat review of 8 Dec 2026: amphibians of the Andes).

GBIF, OpenAlex and every page are fakes; nothing leaves the test."""
from __future__ import annotations

import urllib.error
import urllib.parse

import pytest

from swarmbly_app import compose, species_query as S, web_reader as R, web_search as W

Q = ("Crea una lista de 10 especies de anfibios en peligro critico de extinción en los Andes, "
     "sobre los 2000 metros sobre el nivel del mar. Haz una tabla con su información y en "
     "resumen de las políticas de conservación en la actualidad. Haz búsquedas en internet.")


@pytest.mark.parametrize("text,taxa,cats,countries,elev,n", [
    (Q, ["Amphibia"], ["CR"], ["VE", "CO", "EC", "PE", "BO", "CL", "AR"], [2000, 9000], 10),
    ("Lista de 5 especies de mamíferos y aves en peligro crítico en Canadá", ["Mammalia", "Aves"], ["CR"],
     ["CA"], None, 5),
    ("¿Qué orquídeas vulnerables hay en Ecuador entre 1000 y 2500 metros?", ["Orchidaceae"], ["VU"], ["EC"],
     [1000, 2500], 10),
    ("Which threatened birds are there in Galápagos?", ["Aves"], ["CR", "EN", "VU"], ["EC"], None, 10),
    ("¿Qué ranas hay en los Andes?", ["Anura"], [], ["VE", "CO", "EC", "PE", "BO", "CL", "AR"], [1500, 9000], 10),
])
def test_a_species_list_question_becomes_gbif_filters(text, taxa, cats, countries, elev, n):
    q = S.parse(text)
    assert q is not None
    assert sorted(q["taxa"]) == sorted(taxa) and q["categories"] == cats
    assert q["countries"] == countries and q.get("elevation") == elev and q["n"] == n


@pytest.mark.parametrize("text", [
    "Escribe un poema sobre las aves",
    "¿Por qué es importante el agua?",
    "Resume mi informe de la finca",
])
def test_other_questions_are_not_species_lists(text):
    assert S.parse(text) is None


def _gbif(asked):
    def fetch(url, timeout, ua):
        asked.append(url)
        qs = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        if "/species/match" in url:
            return {"matchType": "EXACT", "usageKey": 131}
        if "/occurrence/search" in url and qs.get("facet") == ["speciesKey"]:
            return {"count": 900, "facets": [{"field": "SPECIES_KEY", "counts": [
                {"name": "11", "count": 600}, {"name": "12", "count": 200}, {"name": "13", "count": 2}]}]}
        if "/occurrence/search" in url:
            key = qs["taxonKey"][0]
            return {"count": {"11": 600, "12": 200, "13": 2}[key], "facets": [
                {"field": "ELEVATION", "counts": [{"name": "2500.0", "count": 10}, {"name": "3200.0", "count": 80},
                                                  {"name": "4000.0", "count": 10}]},
                {"field": "COUNTRY", "counts": [{"name": "EC", "count": 90}, {"name": "CO", "count": 10}]}]}
        if url.endswith("/vernacularNames?limit=100"):
            return {"results": [{"vernacularName": "Jambato ficticio", "language": "spa"}]}
        if url.endswith("/iucnRedListCategory"):
            return {"code": "CR"}
        if "/species/" in url:
            key = url.rsplit("/", 1)[-1]
            return {"canonicalName": {"11": "Atelopus fictus", "12": "Pristimantis inventus",
                                      "13": "Telmatobius rarus"}[key], "family": "Bufonidae", "order": "Anura"}
        return {}
    return fetch


def test_the_list_comes_from_gbif_records():
    asked = []
    out = S.run(S.parse(Q), "es", fetch=_gbif(asked))
    names = [r["name"] for r in out["rows"]]
    assert names == ["Atelopus fictus", "Pristimantis inventus"]       # 2 records: left out
    assert out["omitted_rare"] == 1
    row = out["rows"][0]
    assert row["vernacular"] == "Jambato ficticio" and row["iucn"] == "CR"
    assert (row["elev_low"], row["elev_mid"], row["elev_high"]) == (2500, 3200, 4000)
    assert row["countries"] == ["EC", "CO"]
    first = next(u for u in asked if "facet=speciesKey" in u)
    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(first).query)
    assert qs["iucnRedListCategory"] == ["CR"] and qs["elevation"] == ["2000,9000"]
    assert "LIVING_SPECIMEN" not in qs["basisOfRecord"]                 # no zoo animals
    assert "Andes" not in first and "Crea" not in first                 # only the filters leave
    assert out["gbif_search"].startswith("https://www.gbif.org/occurrence/search?taxon_key=131")
    hits = S.as_results(out, "es")
    assert hits[0]["provider"] == "gbif" and "UICN CR" in hits[0]["snippet"]
    assert "3200" in hits[0]["snippet"]


def test_the_chat_shows_the_gbif_list_and_gives_it_to_the_model(app_state, monkeypatch):
    from conftest import FakeBackend
    fake = FakeBackend(reply="Según [W1] y [W2]…")
    app_state.backends.resolve = lambda config=None: fake          # type: ignore[method-assign]
    app_state.config.update({"evidence": {"enabled": True, "providers": ["wikipedia"]},
                             "web": {"species_query": True},
                             "compose": {"web_missing_names": True}})
    monkeypatch.setattr(S, "_get", _gbif([]))
    monkeypatch.setattr(W, "_get", lambda url, timeout, ua: {"query": {"search": [
        {"title": "Extinción de anfibios", "snippet": "anfibios peligro extinción en el mundo"}]}})
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], Q, mode="local", run_async=False, web_query="anfibios peligro Andes")
    meta = app_state.chat.get_messages(conv["id"])[-1]["meta"]
    found = meta["web_search"]
    assert [h["provider"] for h in found["results"]][:2] == ["gbif", "gbif"]
    assert found["species_query"]["rows"][0]["label"] == "W1"
    prompt = " ".join(m["content"] for m in fake.calls[-1]["messages"])
    assert "Atelopus fictus" in prompt and "no la copies" in prompt
    # a result about another place, with nothing read from it, stays out of the prompt
    loose = next(h for h in found["results"] if h["title"] == "Extinción de anfibios")
    assert loose["used"] is False and "Extinción de anfibios" not in prompt
    assert "No enumeres las que no sirven" in prompt


CATEGORY = ("<html><head><title>Categoría:Anfibios en peligro crítico de extinción</title></head><body><main>"
            "<h1>Categoría:Anfibios en peligro crítico de extinción</h1>"
            "<p>Páginas en la categoría «Anfibios en peligro crítico de extinción».</p><ul>"
            + "".join(f"<li><a href='/wiki/A{i}'>Atelopus especie{i}</a></li>" for i in range(12))
            + "</ul></main></body></html>")


def test_a_category_page_gives_its_list_of_names():
    def fetch(url, timeout):
        return url, "text/html", CATEGORY.encode("utf-8")
    page = R.read_page("https://es.wikipedia.org/wiki/Categor%C3%ADa:X", Q, {}, fetcher=fetch, follow=False)
    assert any(p.startswith(R.LIST_MARK) and "Atelopus especie3" in p for p in page["passages"])


def test_a_refused_page_does_not_use_up_the_pages_and_an_open_copy_is_read():
    pages = {"https://www.mdpi.example.org/2076/15/3156": None, "https://www.mdpi.example.org/2076/15/3156/pdf": None,
             "https://ok.example.gov/a": "<html><body><main><p>Los anfibios de los Andes están en peligro crítico; "
                                         "Telmatobius ficticius vive sobre 3000 m.</p></main></body></html>",
             "https://europepmc.example.org/copy": "<html><body><main><p>Anfibios de los Andes en peligro "
                                                  "crítico de extinción: Atelopus fictus.</p></main></body></html>"}
    opened = []

    def fetch(url, timeout):
        opened.append(url)
        body = pages.get(url)
        if body is None:
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return url, "text/html", body.encode("utf-8")
    found = {"query": "anfibios Andes", "results": [
        {"title": "Conservation in the Andean Highlands", "url": "https://www.mdpi.example.org/2076/15/3156",
         "provider": "searxng", "snippet": "", "label": "W1"},
        {"title": "Conservation in the Andean Highlands (PDF)", "url": "https://www.mdpi.example.org/2076/15/3156/pdf",
         "provider": "searxng", "snippet": "", "label": "W2"},
        {"title": "Anfibios", "url": "https://ok.example.gov/a", "provider": "searxng", "snippet": "", "label": "W3"}]}
    R.read_results(found, Q, {"max_pages": 2}, "all", fetcher=fetch,
                   finder=lambda hit, t: "https://europepmc.example.org/copy")
    w1, w2, w3 = found["results"]
    assert w2["read"] == "same_article" and "https://www.mdpi.example.org/2076/15/3156/pdf" not in opened
    assert w1["open_copy"] == "https://europepmc.example.org/copy" and w1["passages"]
    assert w3["passages"] and found["pages_read"] == 2


def test_a_refused_page_is_tried_once_with_the_browser_engine():
    def fetch(url, timeout):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
    page = R.read_page("https://blocked.example.org/a", "anfibios de los Andes", {}, fetcher=fetch, follow=False,
                       js=lambda url, t: "<html><body><main><p>" + "Anfibios de los Andes en peligro. " * 30
                                         + "</p></main></body></html>")
    assert page["engine"] == "js" and page["passages"]


def test_documents_about_other_animals_stay_out():
    kept = compose.relevant_sources(Q, [
        {"text": "La contabilidad de especies en peligro de extinción y sus listados nacionales."},
        {"text": "Genomes of Galápagos mockingbirds: endangered species and extinction risk."},
        {"text": "Ranas y anfibios en peligro de extinción de los páramos andinos."}])
    assert [k["text"][:5] for k in kept] == ["Ranas"]


def test_pubmed_calls_are_spaced_and_a_refusal_is_retried(monkeypatch):
    import time
    times, calls = [], []

    def fetch(url, timeout, ua):
        times.append(time.monotonic())
        calls.append(url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
        return {"esearchresult": {"idlist": []}}
    W._EUTILS_LAST[0] = 0.0
    assert W._pubmed("anfibios", False, fetch, 5) == []
    assert len(calls) == 2 and times[1] - times[0] >= 1.0
