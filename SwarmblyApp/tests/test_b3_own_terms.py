"""0.9.0b3: the user's own acronyms are not defined from general knowledge
(golden set G07), and an enumerated batch gets one public lookup per item
(golden set G23). All material is fictitious."""
from __future__ import annotations

from swarmbly_app import chat as chat_mod
from conftest import FakeBackend

SOURCES = ["Para ver y controlar un KPZ desde el móvil, instala la app Rondela y un visor VNC.",
           "Usar el KPZ a distancia funciona igual que en su panel."]
QUESTION = "¿Qué es un KPZ y cómo se accede a él desde el móvil?"
PASSAGE = {"text": SOURCES[0], "label": "D1 p1", "source": "kpz_guia.pdf", "rel": "kpz_guia.pdf",
           "start": 0, "end": 10, "doc_id": "d1"}


def test_own_terms_are_the_unexpanded_acronyms_of_the_documents():
    assert chat_mod._own_terms(QUESTION, SOURCES) == ["KPZ"]
    # expanded in the documents: general enough to explain
    assert chat_mod._own_terms("¿Qué es ROH?", ["runs of homozygosity (ROH) were estimated"]) == []
    assert chat_mod._own_terms("¿Qué es ROH?", ["ROH (runs of homozygosity) longer than 1 Mb"]) == []
    # not in the documents at all
    assert chat_mod._own_terms("¿Qué es la UICN?", SOURCES) == []


def test_a_definition_outside_the_sources_is_replaced():
    answer = ("Un KPZ es un equipo cuya guía describe el acceso remoto, aunque no define la sigla; "
              "por lo tanto, fuera de tus fuentes: un KPZ es un tipo de panel de control industrial. "
              "Para acceder, instala un visor VNC [D1 p1].")
    fixed, terms = chat_mod._strip_own_term_definitions(answer, QUESTION, SOURCES, "es")
    assert terms == ["KPZ"] and "panel de control industrial" not in fixed
    assert "Tus fuentes no dicen qué significa KPZ." in fixed and "por lo tanto." not in fixed
    assert fixed.endswith("instala un visor VNC [D1 p1].")


def test_a_paragraph_after_the_marker_is_covered_and_english_too():
    text = "Fuera de tus fuentes: un KPZ suele ser una unidad de control.\nUsa el visor [D1 p1]."
    fixed, terms = chat_mod._strip_own_term_definitions(text, QUESTION, SOURCES, "es")
    assert fixed.splitlines()[0] == "Tus fuentes no dicen qué significa KPZ." and terms == ["KPZ"]
    en = "Outside your sources: a KPZ is likely a control unit. Install the app [D1 p1]."
    fixed, _ = chat_mod._strip_own_term_definitions(en, "What is a KPZ?", SOURCES, "en")
    assert fixed.startswith("Your sources do not say what KPZ stands for.")


def test_an_expansion_in_brackets_spelled_by_the_initials_is_removed():
    fixed, terms = chat_mod._strip_own_term_definitions(
        "El KPZ (Kinetic Pump Zone) se controla con VNC [D1 p1].", QUESTION, SOURCES, "es")
    assert fixed == "El KPZ se controla con VNC [D1 p1]." and terms == ["KPZ"]


def test_what_the_documents_say_is_kept():
    for text in ("Un KPZ es un equipo que se controla desde el móvil [D1 p1].",
                 "Fuera de tus fuentes: los visores VNC son gratuitos. El KPZ se usa igual [D1 p1]."):
        assert chat_mod._strip_own_term_definitions(text, QUESTION, SOURCES, "es") == (text, [])


def _ask(app_state, reply: str, **grounding):
    app_state.chat.retriever = lambda query, terms="", project_id="": [dict(PASSAGE)]
    app_state.chat.retrieval_active = lambda project_id="": True
    if grounding:
        app_state.config.update({f"grounding.{k}": v for k, v in grounding.items()})
    app_state.backends.resolve = lambda config=None: FakeBackend(reply)
    conv = app_state.chat.create_conversation(mode="local")
    app_state.chat.send(conv["id"], QUESTION, mode="local", run_async=False)
    return app_state.chat.get_messages(conv["id"])[-1]


REPLY = "Fuera de tus fuentes: un KPZ es un tipo de panel. Instala un visor VNC [D1 p1]."


def test_through_the_chat_the_guard_is_on_by_default(app_state):
    message = _ask(app_state, REPLY)
    assert "tipo de panel" not in message["content"]
    assert message["meta"]["own_terms_guarded"] == ["KPZ"]


def test_own_terms_off_gives_back_0_9_0b2(app_state):
    message = _ask(app_state, REPLY, own_terms=False)
    assert "tipo de panel" in message["content"]
    assert "own_terms_guarded" not in message["meta"]


BATCH = ("Para cada una de las siguientes especies, indica solo su categoría actual en la Lista Roja de la UICN:\n"
         '\n1. Rondelia acuta\n2. Rondelia minima\n3. Rondelia parvula\n4. Rondelia nigra\n5. Tilocus insularis\n6. Tilocus maculatus\n7. Tilocus ruber\n8. Tilocus longicornis')


def test_batch_item_count():
    assert chat_mod._batch_item_count(BATCH) == 8
    assert chat_mod._batch_item_count("¿Qué es un cucuyo?") == 0
    assert chat_mod._batch_item_count("Según mis notas:\n1. AB1\n2. AB2\n3. AB3") == 0


def test_the_new_settings_are_on_by_default(app_state):
    assert app_state.config.get("grounding")["own_terms"] is True
    assert app_state.config.get("evidence")["batch_entities"] is True


NAMES = ['Rondelia acuta', 'Rondelia minima', 'Rondelia parvula', 'Rondelia nigra', 'Tilocus insularis', 'Tilocus maculatus', 'Tilocus ruber', 'Tilocus longicornis']


def _batch_lookups(app_state, fake_chat, **evidence):
    chat, fake = fake_chat
    app_state.dirs.sources.mkdir(parents=True, exist_ok=True)
    (app_state.dirs.sources / "nota.md").write_text("Rondelia acuta vive en la isla Tilo.", encoding="utf-8")
    app_state.config.update({"lce": {"enabled": True, "level": "C1"},
                             "evidence": {"enabled": True, **evidence}})
    fake.reply = "Lista Roja, Rondelia acuta || Rondelia acuta"   # the expansion step reads this
    asked = []

    class Provider:
        lang = "en"

        def passages(self, entity, focus):
            asked.append(entity)
            return {"title": entity, "url": "https://example.org/x",
                    "text": f"{entity} is assessed as Critically Endangered."}
    chat.public_provider = Provider()
    conv = chat.create_conversation(mode="local")
    chat.send(conv["id"], BATCH, mode="local", run_async=False)
    return asked


def test_a_batch_gets_one_lookup_per_item(app_state, fake_chat):
    asked = _batch_lookups(app_state, fake_chat)
    assert sorted(asked) == sorted(NAMES)                 # every item, not 3


def test_batch_entities_off_gives_back_the_limit(app_state, fake_chat):
    asked = _batch_lookups(app_state, fake_chat, batch_entities=False)
    assert len(asked) == 3


def test_greek_epithets_are_scientific_names_since_0_9_0rc1():
    from swarmbly_app.local_context import binomials
    assert binomials("1. Camarhynchus heliobates\n2. Rondelia acuta") == ["Camarhynchus heliobates",
                                                                         "Rondelia acuta"]
    assert binomials("Para cada uno de los siguientes países, indica su capital") == []


def test_an_unexpected_error_says_where_it_happened(app_state, caplog):
    def broken(config=None):
        raise IndexError("list index out of range")
    app_state.backends.resolve = broken
    conv = app_state.chat.create_conversation(mode="local")
    with caplog.at_level("ERROR", logger="swarmbly.chat"):
        app_state.chat.send(conv["id"], "¿Cuál es la capital de Francia?", mode="local", run_async=False)
    meta = app_state.chat.get_messages(conv["id"])[-1]["meta"]
    assert meta["status"] == "failed" and meta["error_type"] == "IndexError"
    assert meta["error_where"].startswith("test_b3_own_terms.py") is False      # the App's own frame
    assert ".py:" in meta["error_where"]
    assert "Traceback" in caplog.text or caplog.records
