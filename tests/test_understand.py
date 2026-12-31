"""The understanding test (stage 2): its cases, its form check and its verdict."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("numpy", reason="SwarmblyCore needs it")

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
    for name in ("cases.json", "cases_b.json"):
        data = json.loads((ROOT / "bench" / "understand" / name).read_text(encoding="utf-8"))
        texts = {t for c in data["cases"] for t in c["text"].values()}
        assert not texts & {question for question, _answer in ru.core.EXAMPLES}


def test_the_second_set_is_balanced_and_new():
    data = json.loads((ROOT / "bench" / "understand" / "cases_b.json").read_text(encoding="utf-8"))
    kinds = [c["kind"] for c in data["cases"]]
    assert {k: kinds.count(k) for k in ru.KINDS} == {"split": 4, "whole": 4, "personal": 4}
    texts = {c["text"][lang] for c in data["cases"] for lang in data["languages"]}
    assert len(texts) == 72 and not texts & {t for c in DATA["cases"] for t in c["text"].values()}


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
