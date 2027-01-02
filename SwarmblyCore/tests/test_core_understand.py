"""The local model's proposal: what is accepted, asked again or refused."""

from __future__ import annotations

import json

import pytest

from swarmbly_v0 import understand as u

REQUEST = "Compara el corcho y la lana para aislar un techo y recomienda uno."


def answer(**kw):
    base = {"language": "Spanish", "decision": "split", "shared": "", "parts": [
        {"task": "Explica cómo aísla el corcho un techo.", "needs": []},
        {"task": "Explica cómo aísla la lana un techo.", "needs": []},
        {"task": "Recomienda el corcho o la lana.", "needs": [1, 2]}]}
    return json.dumps({**base, **kw}, ensure_ascii=False)


def test_a_good_answer_becomes_a_plan():
    got = u.read_answer(answer(), REQUEST)
    plan = u.to_plan(REQUEST, got)
    assert got.decision == u.SPLIT
    assert plan.topological_levels() == [["t0", "t1"], ["t2"]]
    assert plan.by_id("t2").depends_on == ("t0", "t1")


def test_the_examples_of_the_prompt_are_valid_answers():
    for question, example in u.EXAMPLES:
        got = u.read_answer(json.dumps(example, ensure_ascii=False), question)
        assert got.decision == example["decision"] and got.problem == ""
        assert got.decision != u.SPLIT or not u.other_language(question, got)


def test_prose_around_the_object_is_tolerated():
    assert u.read_answer("Here it is:\n```json\n" + answer() + "\n```", REQUEST).decision == u.SPLIT


@pytest.mark.parametrize("raw, problem", [
    ("I would split it", "did not return JSON"),
    (answer(decision="maybe"), "no decision"),
    (answer(parts=[{"task": "Una.", "needs": []}]), "at least two"),
    (answer(parts=[{"task": "Una.", "needs": []}, {"task": " ", "needs": []}]), "part 2 is empty"),
    (answer(parts=[{"task": "Una.", "needs": []}, {"task": "una", "needs": []}]), "repeats"),
    (answer(parts=[{"task": "Una.", "needs": [2]}, {"task": "Dos.", "needs": []}]), "not before it"),
    (answer(parts=[{"task": "Una.", "needs": [True]}, {"task": "Dos.", "needs": []}]), "not before it"),
    (answer(parts=[{"task": REQUEST + " Ya.", "needs": []}, {"task": "Dos.", "needs": []}]),
     "the whole request"),
    (answer(parts=[{"task": f"Parte {n}.", "needs": []} for n in range(13)]), "more than")])
def test_a_split_that_cannot_be_used_is_never_a_split(raw, problem):
    got = u.read_answer(raw, REQUEST)
    assert got.decision == u.UNKNOWN and problem in got.problem and got.parts == ()


def test_personal_and_whole_survive_a_malformed_rest():
    for kind in (u.PERSONAL, u.WHOLE):
        assert u.read_answer(answer(decision=kind, parts="x"), REQUEST).decision == kind


def test_what_is_shared_never_holds_the_request():
    assert u.read_answer(answer(shared=REQUEST), REQUEST).shared == ""


class Model:
    def __init__(self, *replies):
        self.replies, self.talks = list(replies), []

    def __call__(self, talk, schema):
        self.talks.append(talk)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_an_unusable_answer_is_asked_for_again_with_the_reason():
    model = Model("nothing", answer())
    assert u.understand(REQUEST, model).decision == u.SPLIT
    assert "did not return JSON" in model.talks[1][-1]["content"]


def test_parts_in_another_language_are_asked_for_again_but_not_lost():
    english = answer(parts=[{"task": "Explain how cork insulates.", "needs": []},
                            {"task": "Explain how wool insulates.", "needs": []}])
    assert "corcho" in u.understand(REQUEST, Model(english, answer())).parts[0].task
    assert "cork" in u.understand(REQUEST, Model(english, english)).parts[0].task
    assert "cork" in u.understand(REQUEST, Model(english, "nothing")).parts[0].task


@pytest.mark.parametrize("replies", [("no", "no"), (OSError("closed"),)])
def test_no_answer_is_unknown_and_never_a_permission(replies):
    got = u.understand(REQUEST, Model(*replies))
    assert got.decision == u.UNKNOWN and got.problem


def test_the_person_edits_and_removes_parts():
    got = u.edited(u.read_answer(answer(), REQUEST),
                   [{"part": 3, "task": "Recomienda uno."}, {"part": 2, "task": "La lana."}])
    assert [(p.task, p.needs) for p in got.parts] == [("La lana.", ()), ("Recomienda uno.", (1,))]
    assert len(u.to_plan(REQUEST, u.edited(got, [{"part": 1, "task": "Solo una."}])).tasks) == 1


def test_invisible_characters_do_not_reach_the_card():
    got = u.read_answer(answer(parts=[{"task": "El cor\u202echo\u200b.", "needs": []},
                                      {"task": "La lana.", "needs": []}]), REQUEST)
    assert got.parts[0].task == "El corcho."


def test_parts_that_differ_in_a_symbol_are_two_parts():
    got = u.read_answer(answer(parts=[{"task": "Explica C++.", "needs": []},
                                      {"task": "Explica C#.", "needs": []}]), REQUEST)
    assert got.decision == u.SPLIT


def test_only_the_decision_can_be_asked():
    cut = '{"language": "Spanish", "decision": "split", "parts": [{"task": "Uno'
    got = u.understand(REQUEST, Model(cut), parts_wanted=False)
    assert got.decision == u.SPLIT and got.parts == ()
    assert u.read_answer(cut, REQUEST).decision == u.UNKNOWN
    assert u.read_answer(cut.replace("split", "personal"), REQUEST).decision == u.PERSONAL


def test_a_correction_cannot_paste_the_whole_request():
    got = u.read_answer(answer(), REQUEST)
    with pytest.raises(ValueError):
        u.edited(got, [{"part": 1, "task": f"Haz: {REQUEST}"}], request=REQUEST)
    with pytest.raises(ValueError):
        u.edited(got, [{"part": 1, "task": "a"}], REQUEST, REQUEST)


def linked():
    return u.read_answer(answer(programs=True, parts=[
        {"task": "Limpia la tabla.", "gives": "datos/limpio.csv", "needs": []},
        {"task": "Ordena la tabla.", "gives": "orden.csv", "needs": [1]},
        {"task": "Explica el resultado.", "gives": "", "needs": [2]},
        {"task": "Resume la explicación.", "gives": "orden.csv", "needs": [3]}]), REQUEST)


def test_the_files_that_join_the_parts_are_written_by_code():
    got = linked()
    assert u.instruction(got, 1) == "Limpia la tabla.\nOUTPUT → limpio.csv"
    assert u.instruction(got, 2) == "Ordena la tabla.\nINPUT ← limpio.csv\nOUTPUT → orden.csv"
    assert got.parts[3].gives == ""                 # one file, one author
    assert u.missing_files(got, 2, "abre LIMPIO.csv") == ("orden.csv",)


def test_a_part_waits_only_for_what_it_has_to_read_as_text():
    plan = u.to_plan(REQUEST, linked())
    assert [t.depends_on for t in plan.tasks] == [(), (), (), ("t2",)]


def test_removing_a_part_removes_its_file_from_the_others():
    got = u.edited(linked(), [{"part": 2, "task": "Ordena la tabla."},
                              {"part": 3, "task": "Explica."}])
    assert u.instruction(got, 1) == "Ordena la tabla.\nOUTPUT → orden.csv"
    assert u.receives(got, 2) == ("orden.csv",)


def test_a_file_joins_programs_and_nothing_else():
    """The 9B gave «peru.txt» to «the capital of Peru», and a comparison that
    the recommendation then never saw (first run of 0.11.0b3)."""
    parts = [{"task": "Di la capital de Perú.", "about": "Perú", "gives": "peru.txt", "needs": []},
             {"task": "Di la capital de Chile.", "about": "Chile", "gives": "chile.txt", "needs": []},
             {"task": "Compara las dos.", "gives": "", "needs": [1, 2]}]
    got = u.read_answer(answer(programs=False, parts=parts), REQUEST)
    assert [p.gives for p in got.parts] == ["", "", ""]
    assert [p.about for p in got.parts] == ["Perú", "Chile", ""]
    assert u.to_plan(REQUEST, got).by_id("t2").depends_on == ("t0", "t1")


def test_a_program_nobody_reads_is_asked_about_once():
    parts = [{"task": "Limpia la tabla.", "gives": "a.csv", "needs": []},
             {"task": "Ordena la tabla.", "gives": "b.csv", "needs": [1]},
             {"task": "Exporta la tabla.", "gives": "c.csv", "needs": [1]}]
    loose = answer(programs=True, parts=parts)
    model = Model(loose, loose)
    got = u.understand(REQUEST, model)
    assert 'no part reads "b.csv"' in model.talks[1][-1]["content"]
    assert got.decision == u.SPLIT and [p.gives for p in got.parts] == ["a.csv", "", ""]


def test_a_part_rewritten_about_another_thing_loses_its_subject():
    proposal = u.Understanding(u.SPLIT, parts=(u.Part("Capital de Kenia.", about="Kenia"),
                                               u.Part("Capital de Perú.", about="Perú")))
    new = u.edited(proposal, [{"part": 1, "task": "Capital de Uganda."},
                              {"part": 2, "task": "Solo la capital de Perú."}])
    assert [p.about for p in new.parts] == ["", "Perú"]
