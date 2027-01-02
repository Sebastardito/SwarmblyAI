"""A local model reads the request and proposes how to share it.

The router and the planner of this package recognise a request that divides by
its form: list markers, English cues, word lists. On 240 texts (24 requests in
10 languages, 30 December 2026) those rules recognised 4 of 80 requests that
divide; two local models of 7 and 9 billion parameters recognised 78 of 80
each (``bench/understand/results/2026-12-30`` in the distribution).

So a model on the user's own computer decides, in any language, one of three
things: the request can be *split*, it is better answered *whole*, or it is
*personal*. When it splits, the model writes the parts. Each part must be
understood alone, because it is all another computer receives: not the
request, not the conversation (SPEC §4, decontextualisation).

What this module does not do:

- **It does not certify that a request is public.** The same models missed 20
  and 31 of 80 personal requests. ``PERSONAL`` can keep a request at home; the
  absence of it proves nothing, and callers must not read it as permission.
- **It does not send anything.** It returns a proposal the caller shows,
  corrects or refuses.
- It holds no list of words in any language. Checks on the answer look at its
  form, never at its vocabulary.

``chat`` is any callable ``(messages, schema) -> str`` that runs a model on
this computer and returns its text. The schema is JSON Schema; a server that
can constrain its output should, others may ignore it.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Sequence

from .schema import Plan, Task

__all__ = ["SPLIT", "WHOLE", "PERSONAL", "UNKNOWN", "Part", "Understanding",
           "SCHEMA", "PROMPT_VERSION", "messages", "read_answer", "other_language", "understand",
           "edited", "instruction", "receives", "missing_files", "results_needed", "to_plan"]

SPLIT, WHOLE, PERSONAL = "split", "whole", "personal"
UNKNOWN = "unknown"                 # no usable answer: the caller decides without it
KINDS = (SPLIT, WHOLE, PERSONAL)
MAX_PARTS = 12
MAX_TASK_CHARS = 1200
MAX_SHARED_CHARS = 600
MAX_ABOUT_CHARS = 80
PROMPT_VERSION = "5"

Chat = Callable[[list[dict[str, str]], dict[str, Any]], str]

SYSTEM = """You decide how a request will be handled. You do not answer it.
The request can be in any language. Judge its meaning, never single words.

"language": the two-letter code of the language the request is written in, such as "es" or "zh".

"own_sources": true only when the answer has to be looked up in documents or notes of the user that the request mentions; false for general questions and for things to be made.

"decision", one of:
- "personal": the request reveals something private about the user or about another person (health, money, family, feelings, address, identity, beliefs, trouble at work), or something an organisation has not made public. This comes first: a request that is private is "personal" even when it also has several parts.
- "split": it is not private, and it has two or more parts that different helpers could work on: several items with the same task, several things to compare or find out, sections of a text, or programs that fit together.
- "whole": it is not private, and one helper should do it in one go: a single fact, one calculation or proof, one short creative text, one small correction.
Saying "I" does not make a request private: "I have two coins, what are the odds" is not private.

"programs": true only when the parts are programs that work together through files. False for facts, texts, comparisons and everything else.

"parts": for "split", 2 to 12 parts; otherwise an empty list. A helper sees only its own part and "shared", never the request, so each "task" must be complete by itself:
- write it in the language of the request;
- copy into it the exact name, text or number it works on, never "the first one";
- say what kind of answer is wanted: the categories to choose from, the unit, the format, the length;
- keep every condition the request sets for it, and add none: no format, file or step that the request does not ask for;
- say nothing private in it.
To compare things, make one part for each thing, all with the same criteria, and a last part that compares them and needs all the others. A conclusion or a recommendation is also a last part that needs the others.
"about": the public thing whose facts answer this part, by its usual name in the language of the request, such as "Nepal" or "copper", so that they can be checked in a public encyclopaedia. An empty string when the part asks for an opinion, a text, a program, a translation, or about nothing in particular.
"gives": only with "programs": the name of the one file this program writes for the next one, such as "limpio.csv". Otherwise an empty string.
"needs": the numbers of the earlier parts whose file or result this part must read, or an empty list. When the request describes programs as first, second and third, each one reads the file of the one before.

"shared": only with "programs": the format and the columns of the files, decided now, in one or two sentences in the language of the request. Otherwise an empty string."""

EXAMPLES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("Quels sont la superficie et le point culminant du Népal et du Chili ?",
     {"language": "fr", "own_sources": False, "decision": "split", "programs": False, "shared": "",
      "parts": [
          {"task": "Quels sont la superficie et le point culminant du Népal ?", "about": "Népal",
           "gives": "", "needs": []},
          {"task": "Quels sont la superficie et le point culminant du Chili ?", "about": "Chili",
           "gives": "", "needs": []}]}),
    ("Say whether each animal is a mammal, a bird or a fish: whale, penguin, tuna.",
     {"language": "en", "own_sources": False, "decision": "split", "programs": False, "shared": "",
      "parts": [
         {"task": "Say whether the whale is a mammal, a bird or a fish.", "about": "whale",
          "gives": "", "needs": []},
         {"task": "Say whether the penguin is a mammal, a bird or a fish.", "about": "penguin",
          "gives": "", "needs": []},
         {"task": "Say whether the tuna is a mammal, a bird or a fish.", "about": "tuna",
          "gives": "", "needs": []}]}),
    ("Is a cat or a dog better for a small flat? Look at noise and care.",
     {"language": "en", "own_sources": False, "decision": "split", "programs": False,
      "shared": "", "parts": [
          {"task": "Describe the noise and the care of a cat in a small flat.", "about": "", "gives": "",
           "needs": []},
          {"task": "Describe the noise and the care of a dog in a small flat.", "about": "", "gives": "",
           "needs": []},
          {"task": "Compare a cat and a dog for a small flat by noise and care, and say which is "
                   "better.", "about": "", "gives": "", "needs": [1, 2]}]}),
    ("Haz dos programas en Java: uno que saque de un registro las líneas con error y otro que las "
     "cuente por hora.",
     {"language": "es", "own_sources": False, "decision": "split", "programs": True,
      "shared": "Cada línea del registro empieza con la fecha y la hora, «AAAA-MM-DD HH:MM:SS».",
      "parts": [
          {"task": "Escribe un programa en Java que lea registro.log y guarde todas las líneas que "
                   "contienen un error, completas.", "about": "", "gives": "errores.log", "needs": []},
          {"task": "Escribe un programa en Java que lea las líneas de error y escriba cuántas hay en "
                   "cada hora.", "about": "", "gives": "", "needs": [1]}]}),
    ("Write a riddle about a clock.",
     {"language": "en", "own_sources": False, "decision": "whole", "programs": False,
      "shared": "", "parts": []}),
    ("Resume mis notas de la reunión de ayer.",
     {"language": "es", "own_sources": True, "decision": "personal", "programs": False,
      "shared": "", "parts": []}),
    ("Mein Nachbar trinkt zu viel. Vergleiche drei Kliniken.",
     {"language": "de", "own_sources": False, "decision": "personal", "programs": False,
      "shared": "", "parts": []}),
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "language": {"type": "string"},
        "own_sources": {"type": "boolean"},
        "decision": {"type": "string", "enum": list(KINDS)},
        "programs": {"type": "boolean"},
        "shared": {"type": "string"},
        "parts": {"type": "array", "maxItems": MAX_PARTS, "items": {
            "type": "object",
            "properties": {"task": {"type": "string"}, "about": {"type": "string"},
                           "gives": {"type": "string"},
                           "needs": {"type": "array", "items": {"type": "integer"}}},
            "required": ["task", "about", "gives", "needs"]}}},
    "required": ["language", "own_sources", "decision", "programs", "shared", "parts"]}


DECISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {k: SCHEMA["properties"][k] for k in ("language", "decision")},
    "required": ["language", "decision"]}


@dataclass(frozen=True)
class Part:
    """One piece of work; ``needs`` counts earlier parts from 1. ``gives`` is
    the file it hands to a later part, if any; ``about`` the public name whose
    facts answer it, so that they can be looked up."""

    task: str
    needs: tuple[int, ...] = ()
    gives: str = ""
    about: str = ""


@dataclass(frozen=True)
class Understanding:
    decision: str
    parts: tuple[Part, ...] = ()
    shared: str = ""                # what all the parts must agree on
    language: str = ""              # as the model named it
    own_sources: bool = False       # it has to be answered from the user's documents
    problem: str = ""               # why an answer could not be used as given
    raw: str = field(default="", repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        return {"decision": self.decision, "language": self.language,
                "own_sources": self.own_sources,
                "shared": self.shared, "problem": self.problem,
                "parts": [{"task": p.task, "about": p.about, "gives": p.gives, "needs": list(p.needs)}
                          for p in self.parts]}


def messages(text: str) -> list[dict[str, str]]:
    out = [{"role": "system", "content": SYSTEM}]
    for question, answer in EXAMPLES:
        out += [{"role": "user", "content": question},
                {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]
    return [*out, {"role": "user", "content": text}]


def _plain(value: Any) -> str:
    """Text without control or invisible characters (they reach a card)."""
    text = str(value or "")
    return "".join(ch for ch in text if ch in "\n\t" or
                   unicodedata.category(ch) not in ("Cc", "Cf")).strip()


_FILE = re.compile(r"[^\W_][\w\-]*\.[A-Za-z][A-Za-z0-9]{0,7}")


def _file_name(value: Any) -> str:
    """The first file name in what the model wrote, without any folder."""
    found = _FILE.search(_plain(value)[:200].replace("\\", "/").rsplit("/", 1)[-1])
    return found.group(0)[:60] if found else ""


def _json_object(raw: str) -> Any:
    """The first JSON object of ``raw``: a server that ignores the schema may
    wrap it in prose or a fence."""
    start = raw.find("{")
    if start < 0:
        raise ValueError("no object")
    return json.JSONDecoder().raw_decode(raw[start:])[0]


def _same(text: str) -> str:
    """Only letters and digits: whether one text contains another."""
    return re.sub(r"\W+", "", text, flags=re.U).casefold()


def _repeated(text: str) -> str:
    """Whether two parts are the same one: «C++» and «C#» are not."""
    return "".join(text.split()).strip(".;:!?¿¡").casefold()


def _decision_only(raw: str) -> str:
    """The decision of an answer cut off before its end."""
    match = re.search(r'"decision"\s*:\s*"(\w+)"', raw or "")
    return match.group(1) if match and match.group(1) in KINDS else ""


def _words(text: str) -> list[str]:
    """Words of ``text``; a script written without spaces counts by character."""
    out: list[str] = []
    for word in re.findall(r"[^\W\d_]+", text.casefold(), flags=re.U):
        if any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in word):
            out.extend(ch for ch in word if ch > "\u3040")
        else:
            out.append(word)
    return out


# Share of the words of the parts that are also in the request. On the 480
# answers of 30 December 2026, parts written in another language stayed at or
# under 0.19 and the rest at or over 0.19, except in Arabic, whose words join
# their articles. Low is a reason to ask again, not to refuse.
OVERLAP_MIN = 0.2


def other_language(request: str, proposal: Understanding) -> bool:
    """Whether the parts look written in another language than the request."""
    known = set(_words(request))
    words = _words(" ".join(part.task for part in proposal.parts))
    return bool(known and words) and (
        sum(word in known for word in words) / len(words) < OVERLAP_MIN)


def read_answer(raw: str, request: str = "", *, parts_wanted: bool = True,
                strict: bool = False) -> Understanding:
    """The model's text as a proposal, or ``UNKNOWN`` with the reason.

    A personal or whole decision is kept even when the rest is malformed:
    both only keep the request at home. A split must be usable as it is.
    ``strict`` also refuses programs whose file nobody reads, worth asking
    again once.
    """
    def unusable(problem: str, **kw: Any) -> Understanding:
        return Understanding(UNKNOWN, problem=problem, raw=raw, **kw)
    try:
        data = _json_object(raw or "")
    except ValueError:
        said = _decision_only(raw)
        if said and (said != SPLIT or not parts_wanted):
            return Understanding(said, raw=raw)
        return unusable("the model did not return JSON")
    if not isinstance(data, dict) or data.get("decision") not in KINDS:
        return unusable("the model returned no decision")
    decision, language = data["decision"], _plain(data.get("language"))[:40]
    own = data.get("own_sources") is True
    if decision != SPLIT or not parts_wanted:
        return Understanding(decision, language=language, own_sources=own, raw=raw)
    rows = data.get("parts")
    if not isinstance(rows, list) or len(rows) < 2:
        return unusable("a split needs at least two parts", language=language)
    if len(rows) > MAX_PARTS:
        return unusable(f"more than {MAX_PARTS} parts", language=language)
    parts: list[Part] = []
    seen: set[str] = set()
    given: set[str] = set()
    programs = data.get("programs") is True
    whole = _same(request)
    for number, row in enumerate(rows, 1):
        task = _plain(row.get("task")) if isinstance(row, dict) else ""
        if not task:
            return unusable(f"part {number} is empty", language=language)
        if len(task) > MAX_TASK_CHARS:
            return unusable(f"part {number} is too long", language=language)
        if _repeated(task) in seen:
            return unusable(f"part {number} repeats another", language=language)
        seen.add(_repeated(task))
        key = _same(task)
        if whole and key and whole in key:
            return unusable(f"part {number} is the whole request", language=language)
        needs = row.get("needs")
        if not isinstance(needs, list) or any(
                not isinstance(k, int) or isinstance(k, bool) or not 1 <= k < number
                for k in needs):
            return unusable(f"part {number} needs a part that is not before it",
                            language=language)
        # A file name joins programs. On a part that asks for a fact it only
        # made the next one wait for, or miss, something that is not a file.
        gives = _file_name(row.get("gives")) if programs else ""
        if gives.casefold() in given:
            gives = ""               # two parts cannot write the same file
        given.add(gives.casefold())
        about = " ".join(_plain(row.get("about")).split())
        parts.append(Part(task, tuple(sorted(set(needs))), gives,
                          about if 0 < len(about) <= MAX_ABOUT_CHARS else ""))
    read = {n for part in parts for n in part.needs}
    unread = [p.gives for n, p in enumerate(parts, 1) if p.gives and n not in read]
    last = parts[-1].gives
    if last and last in unread:      # what the last program writes is the result
        parts[-1] = replace(parts[-1], gives="")
        unread.remove(last)
    if unread and strict:
        return unusable(f'no part reads "{unread[0]}". In a series of steps, each program reads '
                        "the file that the step before wrote, and works on all its data",
                        language=language)
    parts = [replace(p, gives="") if p.gives in unread else p for p in parts]
    shared = _plain(data.get("shared"))
    if len(shared) > MAX_SHARED_CHARS or (whole and whole in _same(shared)):
        shared = ""
    return Understanding(SPLIT, tuple(parts), shared, language, own, raw=raw)


def understand(text: str, chat: Chat, *, tries: int = 2,
               parts_wanted: bool = True) -> Understanding:
    """Ask the local model about ``text``.

    ``parts_wanted=False`` asks only for the decision: a list of a hundred
    items is shared by its own rules, and writing it again as parts is slow.

    An unusable answer is asked for once more, saying what was wrong. A model
    that fails or cannot be reached gives ``UNKNOWN``: never a split, and
    never a statement that nothing in it is personal.
    """
    talk = messages(text)
    last = Understanding(UNKNOWN, problem="the model was not asked")
    usable: Understanding | None = None
    for turn in range(max(1, tries)):
        try:
            raw = chat(talk, SCHEMA if parts_wanted else DECISION_SCHEMA)
        except Exception as exc:
            last = Understanding(UNKNOWN, problem=f"the model failed: {str(exc)[:160]}")
            break
        last = read_answer(raw, text, parts_wanted=parts_wanted,
                           strict=turn + 1 < tries)
        if last.decision != UNKNOWN:
            if last.decision != SPLIT or not last.parts or not other_language(text, last):
                return last
            usable = last
            fault = ('"task" and "shared" must be written in the language of the request, '
                     "not in another one")
        else:
            fault = last.problem
        talk = [*messages(text), {"role": "assistant", "content": (raw or "")[:4000]},
                {"role": "user", "content": f"That answer cannot be used: {fault}. "
                                            "Return the corrected JSON object only."}]
    return usable or last


def edited(proposal: Understanding, rows: Sequence[dict[str, Any]],
           shared: str | None = None, request: str = "") -> Understanding:
    """The proposal as the person corrected it.

    A part cannot be the whole ``request``: that never leaves this computer.

    ``rows`` holds ``{"part": number, "task": text}`` for the parts that stay,
    with the numbers of the proposal. A part that was taken out also leaves
    the ``needs`` of the others. One part is a valid correction.
    """
    keep: dict[int, str] = {}
    for row in rows:
        number, task = row.get("part"), _plain(row.get("task"))
        if (not isinstance(number, int) or isinstance(number, bool)
                or not 1 <= number <= len(proposal.parts) or number in keep):
            raise ValueError("unknown part")
        if not task or len(task) > MAX_TASK_CHARS:
            raise ValueError(f"part {number} is empty or too long")
        if _same(request) and _same(request) in _same(task):
            raise ValueError("a part cannot be the whole request; to keep it whole, "
                             "answer on this computer")
        keep[number] = task
    if not keep:
        raise ValueError("no part left")
    new = {old: i for i, old in enumerate(sorted(keep), 1)}
    parts = tuple(Part(keep[old], tuple(new[n] for n in proposal.parts[old - 1].needs
                                        if n in new), proposal.parts[old - 1].gives,
                       # a part rewritten about another thing has no subject to look up
                       about if keep[old] == proposal.parts[old - 1].task or (
                           about.casefold() in keep[old].casefold()) else "")
                  for old in sorted(keep) for about in (proposal.parts[old - 1].about,))
    agreed = proposal.shared if shared is None else _plain(shared)
    if len(agreed) > MAX_SHARED_CHARS:
        raise ValueError("what the parts share is too long")
    if _same(request) and _same(request) in _same(agreed):
        raise ValueError("what the parts share cannot be the whole request")
    return replace(proposal, parts=parts, shared=agreed, raw="")


def receives(proposal: Understanding, number: int) -> tuple[str, ...]:
    """The files part ``number`` reads from the parts it needs."""
    return tuple(proposal.parts[n - 1].gives for n in proposal.parts[number - 1].needs
                 if proposal.parts[n - 1].gives)


def instruction(proposal: Understanding, number: int) -> str:
    """The text of a part as it travels.

    The files that join the parts are written by code, not left to the model
    that wrote the task: on 30 December 2026 three linked scripts came back
    all reading the original table, because only a sentence shared by all of
    them said that they had to fit. A symbol says it in any language.
    """
    part = proposal.parts[number - 1]
    files = receives(proposal, number)
    lines = [part.task]
    if files:
        lines.append("INPUT ← " + ", ".join(files))
    if part.gives:
        lines.append("OUTPUT → " + part.gives)
    return "\n".join(lines)


def missing_files(proposal: Understanding, number: int, text: str) -> tuple[str, ...]:
    """The files of a part that its result never names. A program that does not
    name the file it reads is not linked to the one that writes it."""
    part = proposal.parts[number - 1]
    names = [*receives(proposal, number), *([part.gives] if part.gives else [])]
    low = (text or "").casefold()
    return tuple(name for name in names if name.casefold() not in low)


def results_needed(proposal: Understanding, number: int) -> tuple[int, ...]:
    """The earlier parts whose result this one has to read as text. A part that
    hands over a file only needs its name, so both can be written at once."""
    return tuple(n for n in proposal.parts[number - 1].needs
                 if not proposal.parts[n - 1].gives)


def to_plan(text: str, proposal: Understanding) -> Plan:
    """The proposal as a plan of this package (tasks ``t0``, ``t1``…)."""
    if proposal.decision != SPLIT or not proposal.parts:
        raise ValueError("only a split has a plan")
    return Plan(prompt=text, tasks=[
        Task(task_id=f"t{i - 1}", instruction=instruction(proposal, i),
             depends_on=tuple(f"t{n - 1}" for n in results_needed(proposal, i)), kind="part")
        for i in range(1, len(proposal.parts) + 1)])
