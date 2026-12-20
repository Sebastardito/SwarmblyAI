"""T15.2 (F3): Spanish questions about English documents.

Fictitious reproductions of what the golden set showed on App 0.9.0b1:

* «los grillos de Norteamérica»: the question names a region in Spanish and
  the English paper says "North America". The topic filter kept a passage only
  if it named the region as the question wrote it, so with keywords that said
  "North American" (one model) no passage was left and the answer came from
  general knowledge; with keywords that said "North America" (the other) it
  was found.
* «el rascón» and the goat eradication: the rail paper was found, and two
  paragraphs of an unrelated English paper (mockingbirds, same archipelago)
  were added by the other-language step, which kept the first two paragraphs
  in another language with no keyword in common. The model then took the
  mockingbirds' colonisation dates for the rail.
* the same folder given as the personal sources and as an extra folder was
  read twice: every passage twice among the candidates and small documents
  twice in the prompt.

Each change has a setting; off is 0.9.0b1.
"""

from __future__ import annotations

from swarmbly_app.inference.base import GenerationResult

RAIL = """# ent0217

Abstract. The Galapagos rail arrived in the Galapagos archipelago about 1.2 million years ago. We sequenced 39 genomes from seven Galapagos islands.

Feral goats were removed from several Galapagos islands. The goat eradication programme succeeded and the Galapagos rail populations recovered after the goat eradication.

Inbreeding of the Galapagos rail was higher on islands where goats had grazed for longer, before the eradication.

The Galapagos rail is a small, nearly flightless bird of the humid highlands of the Galapagos islands.

Goats removed the dense vegetation the Galapagos rail needs; after the eradication of goats the vegetation returned.

Rail genomes from islands without goats showed fewer long runs of homozygosity than islands with goats.

Arrival of the rail in the Galapagos was dated with a molecular clock calibrated on island ages.

Conservation of the Galapagos rail depends on keeping goats off the islands after the eradication.
"""

MOCKINGBIRD = """# mb_genomes

Mockingbirds colonised the Galapagos islands between 1.6 and 5.5 million years ago, according to dated phylogenies.

Lineages spread from the older Galapagos islands to the younger ones in a stepping-stone pattern.
"""

CRICKETS = """# hz_paper

Field crickets of eastern North America form a mosaic hybrid zone. Regions of high relative differentiation did not show high absolute differentiation, which does not fit the genomic islands model.

Nuclear divergence between the two cricket species is about four times older than mitochondrial divergence.
"""


class Fake:
    """A local model: keywords for the short keyword step, a fixed answer otherwise."""
    name = "fake"

    def __init__(self, keywords: str):
        self.keywords = keywords
        self.calls: list[list[dict]] = []

    def available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["fake-model:1b"]

    def stream_chat(self, messages, *, model, max_tokens=1024, temperature=0.2,
                    on_delta=None, interrupt=None, system=None, **kw):
        self.calls.append([dict(m) for m in messages])
        text = self.keywords if max_tokens <= 300 else "Según el documento, el dato está en el pasaje."
        return GenerationResult(text=text, model=model, completion_tokens=8, total_ms=1)


def _ask(app_state, tmp_path, files: dict[str, str], question: str, keywords: str,
         settings: dict | None = None, extra_folder_is_sources: bool = False):
    for name, text in files.items():
        (app_state.dirs.sources / name).write_text(text, encoding="utf-8")
    lce = {"enabled": True, "level": "C1", "dense_retrieval": False, "query_expansion": True}
    if extra_folder_is_sources:
        lce["sources_dirs"] = [str(app_state.dirs.sources)]
    lce.update(settings or {})
    app_state.config.update({"evidence.enabled": False, "compose.verify": False, "lce": lce})
    app_state.chat.retriever = lambda query, expansion="", project_id="": (
        app_state.lce.retrieve(query, k=6, expansion=expansion, roots=app_state.c1_roots(project_id)))
    app_state.chat.retrieval_active = lambda project_id="": True
    fake = Fake(keywords)
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], question, run_async=False)
    prompt = "\n".join(str(m.get("content", "")) for m in fake.calls[-1])
    meta = app_state.chat.get_messages(conv["id"])[-1]["meta"]
    return prompt, meta


CRICKET_Q = "¿Cuál fue el mayor hallazgo en el estudio de los grillos de Norteamérica?"
RAIL_Q = "¿Cómo llegó el rascón a Galápagos y qué dice el estudio sobre la erradicación de cabras?"
RAIL_KEYWORDS = "rat, arrival, Galapagos Islands, goat eradication study, Rattus, Capra"


def test_a_region_named_in_spanish_matches_the_english_paper(app_state, tmp_path):
    prompt, meta = _ask(app_state, tmp_path, {"hz_paper.md": CRICKETS}, CRICKET_Q,
                        "North American crickets, largest finding, study")
    assert "mosaic hybrid zone" in prompt
    assert (meta.get("lce") or {}).get("sources")


def test_region_aliases_off_is_the_previous_behaviour(app_state, tmp_path):
    prompt, meta = _ask(app_state, tmp_path, {"hz_paper.md": CRICKETS}, CRICKET_Q,
                        "North American crickets, largest finding, study",
                        {"place_aliases": False})
    assert "mosaic hybrid zone" not in prompt


def _rail_retriever(app_state, calls: list[str]):
    """What LCE returned for G06, with the fused scores it gave: the
    question's search filled four slots with the rail paper (0.026–0.032),
    the per-file cap gave the rest to the mockingbird paper (0.010–0.011); the
    keywords alone ranked the mockingbird paragraphs first."""
    spans = {s["text"]: s for s in app_state.lce.index.spans(app_state.c1_roots(""))}
    rail = [s for t, s in spans.items() if s["source"] == "ent0217.md" and "Galapagos" in t]
    mock = [s for t, s in spans.items() if s["source"] == "mb_genomes.md" and "Galapagos" in t]

    def hit(span, score):
        out = {k: v for k, v in span.items() if k != "index"}
        out["score"] = score
        return out

    def retriever(query, expansion="", project_id=""):
        calls.append(query)
        if expansion:          # the question's own search
            return ([hit(x, sc) for x, sc in zip(rail, (0.032, 0.032, 0.031, 0.026))]
                    + [hit(x, sc) for x, sc in zip(mock, (0.011, 0.010))])
        return [hit(x, 0.03) for x in mock] + [hit(x, 0.02) for x in rail]   # the keywords alone
    return retriever


def _ask_rail(app_state, tmp_path, settings: dict | None = None):
    for name, text in {"ent0217.md": RAIL, "mb_genomes.md": MOCKINGBIRD}.items():
        (app_state.dirs.sources / name).write_text(text, encoding="utf-8")
    lce = {"enabled": True, "level": "C1", "dense_retrieval": False, "query_expansion": True}
    lce.update(settings or {})
    app_state.config.update({"evidence.enabled": False, "compose.verify": False, "lce": lce})
    calls: list[str] = []
    app_state.chat.retriever = _rail_retriever(app_state, calls)
    app_state.chat.retrieval_active = lambda project_id="": True
    fake = Fake(RAIL_KEYWORDS)
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], RAIL_Q, run_async=False)
    return "\n".join(str(m.get("content", "")) for m in fake.calls[-1])


ON = {"document_focus": True, "other_language_strict": True}


def test_both_heuristics_are_off_by_default_since_0_9_0rc1(app_state):
    lce = app_state.config.get("lce")
    assert lce["document_focus"] is False and lce["other_language_strict"] is False
    assert lce["place_aliases"] is True and lce["dedupe_roots"] is True


def test_a_document_that_only_filled_slots_is_left_out(app_state, tmp_path):
    prompt = _ask_rail(app_state, tmp_path, ON)
    assert "goat eradication programme succeeded" in prompt
    assert "1.6 and 5.5 million" not in prompt and "stepping-stone" not in prompt


def test_focus_and_strict_off_is_the_previous_behaviour(app_state, tmp_path):
    prompt = _ask_rail(app_state, tmp_path, {"document_focus": False, "other_language_strict": False})
    assert "goat eradication programme succeeded" in prompt
    assert "1.6 and 5.5 million" in prompt


def test_each_switch_alone_lets_the_mockingbirds_back(app_state, tmp_path):
    # focus alone: the other-language step adds them again as "first two"
    prompt = _ask_rail(app_state, tmp_path, {"document_focus": True, "other_language_strict": False})
    assert "1.6 and 5.5 million" in prompt or "stepping-stone" in prompt
    # strictness alone: the question's own search keeps them
    prompt = _ask_rail(app_state, tmp_path, {"document_focus": False, "other_language_strict": True})
    assert "1.6 and 5.5 million" in prompt or "stepping-stone" in prompt


def test_focus_documents_keeps_notes_and_close_documents():
    from swarmbly_app.chat import _focus_documents
    a = [{"doc_id": "a", "score": 0.032, "source": "a.pdf"}, {"doc_id": "a", "score": 0.026, "source": "a.pdf"}]
    b = [{"doc_id": "b", "score": 0.011, "source": "b.pdf"}]
    note = [{"doc_id": "n", "score": 0.005, "source": "notas.md"}]
    close = [{"doc_id": "c", "score": 0.020, "source": "c.pdf"}]
    assert _focus_documents(a + b + note + close) == a + note + close
    assert _focus_documents(a + [{"doc_id": "b", "source": "b.pdf"}]) == a + [{"doc_id": "b", "source": "b.pdf"}]
    assert _focus_documents(b) == b
    # keyword scores (no embeddings): LCE's own floor applies, nothing more here
    bm25 = [{"doc_id": "a", "score": 3.6, "source": "a.md"}, {"doc_id": "b", "score": 1.0, "source": "b.md"}]
    assert _focus_documents(bm25) == bm25


def test_other_language_strict_adds_no_new_document():
    from swarmbly_app.chat import _other_language
    found = {"doc_id": "rail", "start": 0, "text": "The goat eradication programme succeeded and the rail recovered "
                                                  "on the islands after the goats were removed."}
    more = {"doc_id": "rail", "start": 9, "text": "Rail calls were counted on every island where the goats "
                                                 "had been removed by the programme."}
    other = {"doc_id": "mock", "start": 0, "text": "Mockingbirds colonised the islands between 1.6 and 5.5 "
                                                  "million years ago according to the phylogenies."}

    def retriever(query, expansion, project_id):
        return [other, more]
    q = "¿Qué dice el estudio sobre la erradicación de cabras?"
    assert _other_language(retriever, "goat eradication, islands", q, "p", [found]) == [other, more]
    assert _other_language(retriever, "goat eradication, islands", q, "p", [found], strict=True) == [more]
    # nothing found in English yet: the step works as before
    assert _other_language(retriever, "goat eradication, islands", q, "p", [], strict=True) == [other, more]


def test_a_folder_given_twice_is_read_once(app_state, tmp_path):
    assert len(app_state.c1_roots("")) == 1
    app_state.config.update({"lce": {"sources_dirs": [str(app_state.dirs.sources)]}})
    assert len(app_state.c1_roots("")) == 1
    app_state.config.update({"lce": {"dedupe_roots": False}})
    assert len(app_state.c1_roots("")) == 2


def test_a_small_note_is_not_given_twice(app_state, tmp_path):
    note = "# nota AB1\n\nCosecha del lote AB1: segunda semana de junio. Muestra de suelo para nitrógeno.\n"
    prompt, _ = _ask(app_state, tmp_path, {"nota_ab1.md": note}, "¿Cuándo se cosecha el lote AB1?",
                     "harvest, lot AB1", extra_folder_is_sources=True)
    assert prompt.count("Muestra de suelo para nitrógeno") == 1
    prompt, _ = _ask(app_state, tmp_path, {"nota_ab1.md": note}, "¿Cuándo se cosecha el lote AB1?",
                     "harvest, lot AB1", {"dedupe_roots": False}, extra_folder_is_sources=True)
    assert prompt.count("Muestra de suelo para nitrógeno") >= 2


def test_relevant_sources_with_and_without_place_aliases():
    from swarmbly_app.compose import relevant_sources
    passage = {"text": "Field crickets of eastern North America form a mosaic hybrid zone with high "
                       "relative differentiation."}
    asked = f"{CRICKET_Q} North American crickets, largest finding, study"
    assert relevant_sources(asked, [passage], place_aliases=True) == [passage]
    assert relevant_sources(asked, [passage]) == []                  # the helper's default is 0.9.0b1
    # a country too: «Estados Unidos» and "United States"
    us = {"text": "Crickets were sampled in the United States, in Connecticut and Virginia."}
    asked_us = "¿Dónde se muestrearon los grillos en Estados Unidos? crickets, sampled, Connecticut"
    assert relevant_sources(asked_us, [us], place_aliases=True) == [us]
    assert relevant_sources(asked_us, [us]) == []
