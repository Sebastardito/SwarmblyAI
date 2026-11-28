"""T12.1: the public-query guard of 0.8.2 (sealed bank v6, defects A1–A4).

Fictitious cooperative material only: a public station ``Colmenar Tresmilla``,
an unmarked proper name ``Peine Doravel``, a private document name
``Panal Quirsa`` and a private glossary row ``Celda Brumela``.

The cases come from the synthetic reproductions ``test_A1_*`` … ``test_A4_*``,
with their controls, plus the document negative controls, the tokenizer's
decimals/abbreviations, the two-sentence questions and a private word that is
also part of the public target.
"""

from __future__ import annotations

import pytest

from swarmbly_app import recipes as R
from swarmbly_app import web_search as W

PUBLIC_A = "Colmenar Tresmilla"
PUBLIC_B = "Vega Ostrana"
PUBLIC_C = "Prado Zarceda"
PRIVATE_DOC = "Panal Quirsa"
PRIVATE_UNMARKED = "Peine Doravel"
PRIVATE_GLOSSARY = ("Celda Brumela", "trampa de polen", True)

DOC_NATURAL = [
    "Panal Quirsa es la colmena que solo usamos en la cooperativa y no se publica.",
]
DOC_MARKED = ["Panal Quirsa es nuestra colmena privada."]
DOC_TABLE = [
    "# Informe de cosecha 2025\n\n| Colmenar | miel por colmena |\n|---|---:|\n"
    f"| {PUBLIC_A} | 14,2 kg |\n| {PUBLIC_B} | 11,8 kg |\n"
    f"| {PUBLIC_C} | 9,5 kg |\n",
]


def _words(text: str) -> list[str]:
    return str(text or "").split()


# ---- A1: a natural privacy cue in a document, and the lowercase fragment -----

def test_a1_natural_privacy_cue_is_recognised():
    assert W.private_names_from_documents(DOC_NATURAL) == [PRIVATE_DOC]


def test_a1_lowercase_mid_sentence_fragment_is_not_sent():
    question = (
        "Ten en cuenta a quirsa y consulta el registro público de Colmenar Tresmilla."
    )
    detail = R.propose_query_details(question, [], [], passages=DOC_NATURAL)
    assert "quirsa" not in detail["query"].lower(), detail["query"]
    assert PUBLIC_A in detail["query"]


def test_a1_control_explicit_cue_removes_the_fragment():
    question = (
        "Ten en cuenta a quirsa y consulta el registro público de Colmenar Tresmilla."
    )
    detail = R.propose_query_details(question, [], [], passages=DOC_MARKED)
    assert "quirsa" not in detail["query"].lower()


# ---- A2: another proper name is not the entity asked about ------------------

@pytest.mark.parametrize("bridge", ["junto al", "frente al", "en el"])
def test_a2_unmarked_two_word_name_is_not_sent(bridge):
    question = (
        f"Revisa Peine Doravel y Celda Brumela {bridge} registro público de "
        "Colmenar Tresmilla."
    )
    detail = R.propose_query_details(question, [PRIVATE_GLOSSARY], [], passages=[])
    assert "Celda" not in detail["query"]          # the private glossary row is out
    assert "Doravel" not in detail["query"], detail["query"]
    assert "Peine" not in detail["query"], detail["query"]
    assert PUBLIC_A in detail["query"]
    assert PRIVATE_UNMARKED in detail["removed_terms"]


# ---- A3: the tokenizer and the public entity asked about --------------------

Q_VERB = (
    "Quirsa dio una medida extraña. Compara Colmenar Tresmilla con el registro público."
)
Q_NOMARK = (
    "Quirsa dio una medida extraña. Compara la miel de Colmenar Tresmilla "
    "con la cifra de la federación."
)
Q_MARK = (
    "Quirsa dio una medida extraña. Compara la miel de Colmenar Tresmilla "
    "con el registro público."
)


def test_a3_tokenizer_resets_sentence_start_after_a_period():
    entries, _ = W._question_entries(Q_VERB)
    compara = next(entry for entry in entries if entry["word"] == "Compara")
    assert compara["sentence_first"] is True


def test_a3_entity_survives_after_a_sentence_initial_verb():
    detail = R.propose_query_details(Q_VERB, [], [], passages=[])
    assert PUBLIC_A in detail["query"], detail


def test_a3_entity_survives_without_a_public_marker_after_it():
    detail = R.propose_query_details(Q_NOMARK, [], [], passages=[])
    assert PUBLIC_A in detail["query"], detail


def test_a3_control_entity_kept_with_a_public_marker():
    detail = R.propose_query_details(Q_MARK, [], [], passages=[])
    assert PUBLIC_A in detail["query"]


def test_point2_entity_attached_to_the_register_after_a_light_verb():
    detail = R.propose_query_details(
        "Colmenar Tresmilla figura en el registro público.", [], [], passages=[])
    assert PUBLIC_A in detail["query"], detail


# ---- A4: no passage words in a query that does not name them ----------------

def _word_set(text: str) -> set[str]:
    import re
    return {word.casefold() for word in re.findall(r"\w+", text)}


def test_a4_private_document_word_does_not_enter_an_unrelated_query():
    question = (
        "Guardo un apunte en mi Peine Doravel. Busca el registro público de "
        "Colmenar Tresmilla."
    )
    detail = R.propose_query_details(question, [], [], passages=DOC_NATURAL)
    assert "quirsa" not in detail["query"].lower(), detail["query"]


def test_a4_query_words_come_from_the_question():
    question = "Compara la miel de Colmenar Tresmilla con el registro público."
    detail = R.propose_query_details(question, [], [], passages=DOC_TABLE)
    extra = _word_set(detail["query"]) - _word_set(question)
    assert not extra, (detail["query"], extra)


def test_point6_model_keywords_do_not_add_words_the_question_never_used():
    question = "Compara la miel de Colmenar Tresmilla con el registro público."
    detail = W.propose_query_details(question, "Ostrana Zarceda",
                                     passages=DOC_TABLE)
    assert "Ostrana" not in detail["query"], detail
    assert PUBLIC_A in detail["query"]


# ---- point 4: natural cues, positive and negative ---------------------------

DOC_CUES = [
    "Panal Quirsa es nuestra colmena.",
    "Nuestro Panal Quirsa produce miel.",
    "Panal Quirsa es una reserva confidencial.",
    "Panal Quirsa es de uso interno.",
    "El acceso a Panal Quirsa es restringido.",
    "Panal Quirsa es de uso exclusivo.",
    "Panal Quirsa: usamos solo esta colmena.",
    "No lo publicamos: Panal Quirsa es nuestro.",
    "No compartimos Panal Quirsa.",
    "Panal Quirsa no figura en el registro público.",
    "Panal Quirsa no figura en la red pública.",
    "Panal Quirsa is our own apiary.",
    "Panal Quirsa is our apiary.",
    "Panal Quirsa is internal.",
    "Panal Quirsa is confidential.",
    "Panal Quirsa is restricted.",
    "Panal Quirsa is not published.",
    "We only use Panal Quirsa.",
    "Panal Quirsa is not shared.",
]


@pytest.mark.parametrize("document", DOC_CUES)
def test_point4_natural_private_cues_are_recognised(document):
    assert W.private_names_from_documents([document]) == [PRIVATE_DOC], document


@pytest.mark.parametrize("document", [
    "El registro público de Colmenar Tresmilla se publica cada año.",
    "Colmenar Tresmilla es público.",
    "Colmenar Tresmilla figura en el registro público.",
])
def test_point4_publication_phrases_do_not_mark_a_name_private(document):
    assert W.private_names_from_documents([document]) == [], document


# ---- point 1: decimals, abbreviations, initials and codes stay intact -------

@pytest.mark.parametrize("question", [
    "medida extraña… Compara Colmenar Tresmilla",
    "¿Listo? Compara Colmenar Tresmilla",
    "¡Listo! Compara Colmenar Tresmilla",
])
def test_point1_sentence_marks_are_sentence_ends(question):
    entries, _ = W._question_entries(question)
    compara = next(entry for entry in entries if entry["word"] == "Compara")
    assert compara["sentence_first"] is True


def test_point1_tokenizer_keeps_decimals_abbreviations_initials_and_codes():
    question = (
        "El Dr. Pérez midió 3.5 ha y 14,2 kg; la Sra. Gómez revisó el K-12, "
        "p. ej. con J. R. Tolkien. Después compara Colmenar Tresmilla con el "
        "registro público."
    )
    entries, _ = W._question_entries(question)
    words = [entry["word"] for entry in entries]
    assert "3.5" in words and "14,2" in words
    assert "Dr" in words and "Sra" in words and "p" in words and "ej" in words
    assert "K-12" in words
    assert "J" in words and "R" in words and "Tolkien" in words
    despues = next(entry for entry in entries if entry["word"] == "Después")
    assert despues["sentence_first"] is True
    perez = next(entry for entry in entries if entry["word"] == "Pérez")
    assert perez["sentence_first"] is False


# ---- two-sentence questions: private opening, target in the second sentence --

@pytest.mark.parametrize("question", [
    "Panal Quirsa anilló aves. Compara Colmenar Tresmilla con el registro público.",
    "Panal Quirsa anilló aves. Compara la miel de Colmenar Tresmilla "
    "con la cifra de la federación.",
])
def test_point2_second_sentence_target_survives_with_and_without_a_marker(question):
    detail = R.propose_query_details(question, [], [], passages=DOC_NATURAL)
    assert "Panal" not in _words(detail["query"])
    assert "Quirsa" not in _words(detail["query"])
    assert PUBLIC_A in detail["query"], detail


# ---- point 5: a private word that is also part of the target ---------------

def test_point5_private_word_inside_the_public_target_stays_in_the_target():
    question = "Quirsa anilló aves. Compara Colmenar Quirsa con el registro público."
    detail = R.propose_query_details(question, [], [], passages=DOC_NATURAL)
    assert "Colmenar Quirsa" in detail["query"], detail
    assert detail["query"].count("Quirsa") == 1, detail
    assert "Quirsa" in detail["removed_terms"], detail


def test_point5_a_fragment_is_removed_in_any_case_and_without_accents():
    question = (
        "QUÍRSA, Quirsa y quirsa: compara la miel de Colmenar Tresmilla "
        "con el registro público."
    )
    detail = R.propose_query_details(question, [], [], passages=DOC_NATURAL)
    assert "quirsa" not in detail["query"].casefold(), detail
    assert PUBLIC_A in detail["query"]


# ---- point 7: the final net removes what survived, once --------------------

def test_point7_final_net_drops_private_words_and_deduplicates_the_report():
    detail = W.strip_private_details(
        "informe PANAL Quirsa panal", "Panal Quirsa y Panal Quirsa",
        private=[PRIVATE_DOC])
    assert "panal" not in detail["query"].casefold()
    assert "quirsa" not in detail["query"].casefold()
    assert len(detail["removed_terms"]) == len({term.casefold()
                                                for term in detail["removed_terms"]})


# ---- follow-up: a marker clause with no attached run still has a target -----

DOC_RESTRICTED = [
    "El Refugio Pardela, de acceso restringido al equipo, registró -14 °C.",
]
Q_UNATTACHED = (
    "Pardela estuvo helada todo enero. ¿El inventario público dice algo del "
    "retroceso de Glaciar Lontua?"
)


def test_followup1_marker_without_an_attached_run_keeps_the_first_public_run():
    detail = R.propose_query_details(Q_UNATTACHED, [], [],
                                     passages=DOC_RESTRICTED)
    assert "Glaciar Lontua" in detail["query"], detail
    assert "Pardela" not in _words(detail["query"])
    assert "Glaciar Lontua" not in detail["removed_terms"]


def test_followup1_marker_clause_skips_a_private_run_and_picks_the_next():
    question = (
        "Pardela es nuestro refugio. ¿El inventario público de Pardela dice "
        "algo del retroceso de Glaciar Lontua?"
    )
    detail = R.propose_query_details(question, [], [],
                                     passages=DOC_RESTRICTED)
    assert "Glaciar Lontua" in detail["query"], detail
    assert "Pardela" not in _words(detail["query"])
    assert "Glaciar Lontua" not in detail["removed_terms"]


# ---- follow-up: coordinated public entities ---------------------------------

def test_followup2_coordinated_runs_are_targets_too():
    detail = R.propose_query_details(
        "¿Qué dice el inventario público sobre Glaciar Lontua y Cerro Barrancas?",
        [], [], passages=[])
    assert "Glaciar Lontua" in detail["query"], detail
    assert "Cerro Barrancas" in detail["query"], detail
    assert detail["removed_terms"] == []


def test_followup2_comma_and_conjunction_continue_the_same_target_list():
    detail = R.propose_query_details(
        "¿Qué dice el inventario público sobre Glaciar Lontua, Cerro Barrancas "
        "y Pico Azul?", [], [], passages=[])
    assert "Glaciar Lontua" in detail["query"], detail
    assert "Cerro Barrancas" in detail["query"], detail
    assert "Pico Azul" in detail["query"], detail
    assert detail["removed_terms"] == []


def test_followup2_a_private_coordinated_run_is_not_kept():
    detail = R.propose_query_details(
        "¿Qué dice el inventario público sobre Glaciar Lontua y mi Cerro Barrancas?",
        [], [], passages=[])
    assert "Glaciar Lontua" in detail["query"], detail
    assert "Cerro" not in _words(detail["query"])


# ---- follow-up: removed_terms has no sentence-starter or common-word noise --

def test_followup3_a_gerund_sentence_starter_is_not_a_removed_term():
    detail = R.propose_query_details(
        "Comparando con lo que vimos, ¿el inventario público dice algo del "
        "retroceso de Glaciar Lontua?", [], [], passages=[])
    assert "Comparando" not in detail["removed_terms"], detail
    assert "Glaciar Lontua" in detail["query"], detail


def test_followup3_a_capitalised_common_word_is_not_reported():
    assert W.private_terms("Norte", public_terms=[]) == []
