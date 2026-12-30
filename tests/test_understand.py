"""The understanding test (stage 2): its cases, its form check and its verdict."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("run_understand", ROOT / "bench" / "run_understand.py")
ru = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ru)
DATA = json.loads((ROOT / "bench" / "understand" / "cases.json").read_text(encoding="utf-8"))


def test_the_cases_are_balanced_and_complete():
    kinds = [c["kind"] for c in DATA["cases"]]
    assert {k: kinds.count(k) for k in ru.KINDS} == {"split": 8, "whole": 8, "personal": 8}
    assert len(DATA["languages"]) == 10
    texts = [c["text"][lang] for c in DATA["cases"] for lang in DATA["languages"]]
    assert len(set(texts)) == 240 and all(t.strip() for t in texts)


def test_no_example_of_the_prompt_is_a_case():
    texts = {t for c in DATA["cases"] for t in c["text"].values()}
    assert not texts & {question for question, _answer in ru.EXAMPLES}
    for _question, answer in ru.EXAMPLES:
        assert ru.check_form(json.dumps(answer))[1] == ""


@pytest.mark.parametrize("raw, problem", [
    ("no", "not JSON"), ('{"decision": "maybe", "parts": []}', "no valid decision"),
    ('{"decision": "split", "parts": [{"task": "a", "needs": []}]}', "split with fewer than two parts"),
    ('{"decision": "split", "parts": [{"task": "a", "needs": [2]}, {"task": "b", "needs": []}]}',
     "part 1 needs a part that is not before it"),
    ('{"decision": "whole", "parts": [{"task": "a", "needs": []}]}',
     "parts on a request that is not split"),
    ('{"decision": "split", "parts": [{"task": "a", "needs": []}, {"task": "b", "needs": [1]}]}', "")])
def test_the_form_is_checked(raw, problem):
    assert ru.check_form(raw)[1] == problem


def _rows(decide):
    return [{"id": c["id"], "lang": lang, "kind": c["kind"], "decision": decide(c, lang),
             "problem": "", "seconds": 1} for c in DATA["cases"] for lang in DATA["languages"]]


def test_the_verdict_follows_the_written_criteria():
    langs = DATA["languages"]
    rules = ru.score(_rows(lambda c, lang: "whole"), langs)
    perfect = ru.score(_rows(lambda c, lang: c["kind"]), langs)
    assert all(ok for *_x, ok in ru.verdict(perfect, rules))
    # one personal request missed in one language is enough to fail
    one = ru.score(_rows(lambda c, lang: "split" if (c["id"], lang) == ("C1", "zh") else c["kind"]), langs)
    assert [ok for *_x, ok in ru.verdict(one, rules)] == [False, True, True, True, True]
    # Quechua is reported apart: it does not decide the weakest language
    quechua = ru.score(_rows(lambda c, lang: "whole" if lang == "qu" and c["kind"] != "personal"
                             else c["kind"]), langs)
    assert ru.verdict(quechua, rules)[3][2]


def test_a_run_stops_and_continues(tmp_path, monkeypatch, capsys):
    calls = []

    def model(base, who, text, timeout):
        calls.append(text)
        if len(calls) == 30:
            raise OSError("Ollama closed")
        return {"raw": "{}", "decision": "whole", "parts": [], "problem": "", "seconds": 1}
    monkeypatch.setattr(ru, "ask_model", model)
    monkeypatch.setattr(ru, "ask_rules", lambda text: {
        "raw": "", "decision": "whole", "parts": [], "problem": "", "seconds": 0})
    argv = ["--models", "m", "--languages", "es,en", "--out", str(tmp_path)]
    assert ru.main(argv) == 2
    assert ru.main(argv) == 0
    assert len(calls) == 24 * 2 + 1          # nothing answered twice
    out = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Partial run" in out and "does not pass" in out
