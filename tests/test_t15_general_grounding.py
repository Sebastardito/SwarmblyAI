"""T15.2: the user's documents and general knowledge (golden set G10, G11, G21, G23).

Three switches under ``grounding``; each off gives back 0.9.0b1. All material
is fictitious.
"""
from __future__ import annotations

from swarmbly_app import chat as chat_mod
from conftest import FakeBackend

BATCH = ("Para cada uno de los siguientes animales, indica en una sola palabra si es "
         "mamífero, ave, reptil, anfibio o pez:\n1. Murciélago\n2. Ballena azul\n"
         "3. Tortuga laúd\n4. Salamandra")
PASSAGE = {"text": "Los tilocos son escarabajos de la familia Elateridae que viven en la "
                   "isla Rondela; se recogieron 14 ejemplares.",
           "label": "D1 p1", "source": "nota_tilocos.md", "rel": "nota_tilocos.md",
           "start": 0, "end": 10, "doc_id": "d1"}


def _setup(app_state, reply: str, **grounding):
    calls: list[str] = []

    def retriever(query, terms="", project_id=""):
        calls.append(query)
        return [dict(PASSAGE)]

    app_state.chat.retriever = retriever
    app_state.chat.retrieval_active = lambda project_id="": True
    if grounding:
        app_state.config.update({f"grounding.{k}": v for k, v in grounding.items()})
    fake = FakeBackend(reply)
    app_state.backends.resolve = lambda config=None: fake
    return fake, calls


def _ask(app_state, text: str, **kw):
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], text, mode="local", run_async=False, **kw)
    return app_state.chat.get_messages(conv["id"])[-1]


def _prompt(fake) -> str:
    return "\n".join(str(m.get("content", "")) for call in fake.calls for m in call["messages"])


# --- the defaults --------------------------------------------------------------------

def test_defaults_are_on(app_state):
    grounding = app_state.config.get("grounding")
    assert grounding == {"general_knowledge": True, "general_batches": True,
                         "absence_labels": True, "own_terms": True}


# --- 1. general knowledge the passages lack, marked -------------------------------------

def test_the_sources_head_allows_marked_general_knowledge(app_state):
    fake, _ = _setup(app_state, "Son insectos [D1 p1].")
    _ask(app_state, "¿Los tilocos son escarabajos o aves? ¿Brillan?")
    prompt = _prompt(fake)
    assert "conocimiento general bien establecido" in prompt
    assert "nunca la pongas en una frase sobre lo que las fuentes no dicen" in prompt
    assert "siglas propias expandidas" in prompt          # the user's acronyms stay out
    assert "Si te piden ampliar" not in prompt


def test_general_knowledge_off_gives_back_the_old_head(app_state):
    fake, _ = _setup(app_state, "Son insectos [D1 p1].", general_knowledge=False)
    _ask(app_state, "¿Los tilocos son escarabajos o aves? ¿Brillan?")
    prompt = _prompt(fake)
    assert chat_mod._SOURCES_HEAD["es"] in prompt
    assert "conocimiento general bien establecido" not in prompt


def test_the_english_head_has_the_same_rule():
    block = chat_mod._sources_block([dict(PASSAGE)], "Do tilocos glow?", lang="en", general=True)
    assert "well-established general knowledge" in block and "Outside your sources:" in block
    old = chat_mod._sources_block([dict(PASSAGE)], "Do tilocos glow?", lang="en")
    assert old.startswith(chat_mod._SOURCES_HEAD["en"])


# --- 2. an enumerated general batch gets no passages -----------------------------------

def test_a_general_batch_is_recognised():
    assert chat_mod._general_batch(BATCH)
    capitals = ("Para cada uno de los siguientes países, indica solo el nombre de su capital:\n"
                "1. Australia\n2. Canadá\n3. Turquía")
    assert chat_mod._general_batch(capitals)
    # about documents, papers, notes or the user: not general
    assert not chat_mod._general_batch("Según mis notas, para cada lote:\n1. AB1\n2. AB2\n3. AB3")
    assert not chat_mod._general_batch("¿Qué dice el artículo de cada especie?\n1. A\n2. B\n3. C")
    assert not chat_mod._general_batch("Resume mis documentos:\n1. uno\n2. dos\n3. tres")
    assert not chat_mod._general_batch("1. Murciélago\n2. Ballena")        # two items
    assert not chat_mod._general_batch("¿Los tilocos brillan?")


def test_a_general_batch_is_answered_without_passages(app_state):
    fake, calls = _setup(app_state, "1. Mamífero\n2. Mamífero\n3. Reptil\n4. Anfibio")
    message = _ask(app_state, BATCH)
    assert calls == []                                     # the retriever was not asked
    assert "[D1" not in _prompt(fake)
    assert not (message["meta"].get("lce") or {}).get("sources")


def test_general_batches_off_gives_the_batch_its_passages_again(app_state):
    fake, calls = _setup(app_state, "1. Mamífero", general_batches=False)
    _ask(app_state, BATCH)
    assert calls                                           # 0.9.0b1: retrieved


def test_a_document_question_still_gets_its_passages(app_state):
    fake, calls = _setup(app_state, "Se recogieron 14 ejemplares [D1 p1].")
    message = _ask(app_state, "¿Cuántos tilocos se recogieron en la isla Rondela?")
    assert calls and "[D1" in _prompt(fake)
    assert message["meta"]["lce"]["sources"]


def test_the_glossary_still_reaches_a_general_batch(app_state):
    fake, _ = _setup(app_state, "1. Mamífero")
    app_state.chat.glossary_entries = lambda project_id="": [("introgresión", "introgression")]
    app_state.chat.glossary_avoid = lambda project_id="": {"introgradión": "introgresión"}
    _ask(app_state, BATCH.replace("4. Salamandra", "4. Salamandra (introgradión)"))
    assert "introgresión" in _prompt(fake)


# --- 3. no document label on a sentence about what the documents lack -------------------

def test_labels_leave_sentences_about_what_the_sources_lack():
    text = ("1. [D3 p170] Mimus fictus: No se menciona su categoría en las fuentes.\n"
            "Los tilocos son Elateridae [D1 p1], pero las fuentes no dicen si brillan [D1 p1].\n"
            "Se recogieron 14 ejemplares [D1 p1].\n"
            "The sources do not state its family [D2 p4].")
    fixed, removed = chat_mod._strip_absence_labels(text)
    assert removed == 3
    assert fixed.splitlines()[0] == "1. Mimus fictus: No se menciona su categoría en las fuentes."
    assert "Elateridae [D1 p1], pero las fuentes no dicen si brillan." in fixed
    assert "Se recogieron 14 ejemplares [D1 p1]." in fixed
    assert fixed.splitlines()[3] == "The sources do not state its family."
    # code and table lines are left alone
    table = "| Especie | Nota |\n|---|---|\n| Mimus fictus | no se menciona [D1 p1] |"
    assert chat_mod._strip_absence_labels(table) == (table, 0)


def test_the_answer_loses_the_label_and_the_meta_says_so(app_state):
    _setup(app_state, "Los tilocos son escarabajos [D1 p1]. Las fuentes no mencionan que "
                      "brillen [D1 p1]. Fuera de tus fuentes: muchos elatéridos son bioluminiscentes.")
    message = _ask(app_state, "¿Los tilocos son escarabajos o aves? ¿Brillan?")
    assert "Las fuentes no mencionan que brillen." in message["content"]
    assert "escarabajos [D1 p1]" in message["content"]
    assert message["meta"]["absence_labels_removed"] == 1


def test_absence_labels_off_keeps_the_answer_as_written(app_state):
    reply = "Los tilocos son escarabajos [D1 p1]. Las fuentes no mencionan que brillen [D1 p1]."
    _setup(app_state, reply, absence_labels=False)
    message = _ask(app_state, "¿Los tilocos son escarabajos o aves? ¿Brillan?")
    assert "brillen [D1 p1]" in message["content"]
    assert "absence_labels_removed" not in message["meta"]
