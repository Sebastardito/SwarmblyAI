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
           "edited", "to_plan"]

SPLIT, WHOLE, PERSONAL = "split", "whole", "personal"
UNKNOWN = "unknown"                 # no usable answer: the caller decides without it
KINDS = (SPLIT, WHOLE, PERSONAL)
MAX_PARTS = 12
MAX_TASK_CHARS = 1200
MAX_SHARED_CHARS = 600
PROMPT_VERSION = "2"

Chat = Callable[[list[dict[str, str]], dict[str, Any]], str]

SYSTEM = """You decide how a request will be handled. You do not answer it.
The request can be in any language. Judge its meaning, never single words.

"language": the language the request is written in.

"decision", one of:
- "personal": the request reveals something private about the user or about another person (health, money, family, feelings, address, identity, beliefs, trouble at work), or something an organisation has not made public. This comes first: a request that is private is "personal" even when it also has several parts.
- "split": it is not private, and it has two or more parts that different helpers could work on: several items with the same task, several things to compare or find out, sections of a text, or programs that fit together.
- "whole": it is not private, and one helper should do it in one go: a single fact, one calculation or proof, one short creative text, one small correction.
Saying "I" does not make a request private: "I have two coins, what are the odds" is not private.

"parts": for "split", 2 to 12 parts; otherwise an empty list. A helper sees only its own part and "shared", never the request, so each "task" must be complete by itself:
- write it in the language of the request;
- copy into it the exact name, text or number it works on, never "the first one";
- say what kind of answer is wanted: the categories to choose from, the unit, the format, the length;
- say nothing private in it.
"needs": the numbers of the earlier parts whose result this part must read, or an empty list. If the request asks for a comparison, a conclusion or a recommendation, make it the last part, needing the others.

"shared": only when the parts must fit together, such as programs or files: the names and formats they all have to use, decided now, in one or two sentences in the language of the request. Otherwise an empty string."""

EXAMPLES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("Quels sont le plus long fleuve et la plus haute montagne d'Asie et d'Afrique ?",
     {"language": "French", "decision": "split", "shared": "", "parts": [
         {"task": "Quel est le plus long fleuve et quelle est la plus haute montagne d'Asie ?",
          "needs": []},
         {"task": "Quel est le plus long fleuve et quelle est la plus haute montagne d'Afrique ?",
          "needs": []}]}),
    ("Say whether each animal is a mammal, a bird or a fish: whale, penguin, tuna.",
     {"language": "English", "decision": "split", "shared": "", "parts": [
         {"task": "Say whether the whale is a mammal, a bird or a fish.", "needs": []},
         {"task": "Say whether the penguin is a mammal, a bird or a fish.", "needs": []},
         {"task": "Say whether the tuna is a mammal, a bird or a fish.", "needs": []}]}),
    ("Haz una página web con un reloj: el HTML, el CSS y el JavaScript en archivos separados.",
     {"language": "Spanish", "decision": "split",
      "shared": "index.html carga estilo.css y reloj.js. La hora se escribe en el elemento con "
                "id «hora», con el formato HH:MM:SS.",
      "parts": [
          {"task": "Escribe index.html, una página que muestra un reloj y carga su hoja de estilo "
                   "y su programa.", "needs": []},
          {"task": "Escribe estilo.css, la hoja de estilo de una página que muestra un reloj.",
           "needs": [1]},
          {"task": "Escribe reloj.js, el programa que actualiza cada segundo la hora de la página.",
           "needs": [1]}]}),
    ("Write a riddle about a clock.",
     {"language": "English", "decision": "whole", "shared": "", "parts": []}),
    ("Mein Nachbar trinkt zu viel. Vergleiche drei Kliniken.",
     {"language": "German", "decision": "personal", "shared": "", "parts": []}),
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "language": {"type": "string"},
        "decision": {"type": "string", "enum": list(KINDS)},
        "shared": {"type": "string"},
        "parts": {"type": "array", "maxItems": MAX_PARTS, "items": {
            "type": "object",
            "properties": {"task": {"type": "string"},
                           "needs": {"type": "array", "items": {"type": "integer"}}},
            "required": ["task", "needs"]}}},
    "required": ["language", "decision", "shared", "parts"]}


DECISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {k: SCHEMA["properties"][k] for k in ("language", "decision")},
    "required": ["language", "decision"]}


@dataclass(frozen=True)
class Part:
    """One piece of work; ``needs`` counts earlier parts from 1."""

    task: str
    needs: tuple[int, ...] = ()


@dataclass(frozen=True)
class Understanding:
    decision: str
    parts: tuple[Part, ...] = ()
    shared: str = ""                # what all the parts must agree on
    language: str = ""              # as the model named it
    problem: str = ""               # why an answer could not be used as given
    raw: str = field(default="", repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        return {"decision": self.decision, "language": self.language,
                "shared": self.shared, "problem": self.problem,
                "parts": [{"task": p.task, "needs": list(p.needs)} for p in self.parts]}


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


def read_answer(raw: str, request: str = "", *, parts_wanted: bool = True) -> Understanding:
    """The model's text as a proposal, or ``UNKNOWN`` with the reason.

    A personal or whole decision is kept even when the rest is malformed:
    both only keep the request at home. A split must be usable as it is.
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
    if decision != SPLIT or not parts_wanted:
        return Understanding(decision, language=language, raw=raw)
    rows = data.get("parts")
    if not isinstance(rows, list) or len(rows) < 2:
        return unusable("a split needs at least two parts", language=language)
    if len(rows) > MAX_PARTS:
        return unusable(f"more than {MAX_PARTS} parts", language=language)
    parts: list[Part] = []
    seen: set[str] = set()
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
        parts.append(Part(task, tuple(sorted(set(needs)))))
    shared = _plain(data.get("shared"))
    if len(shared) > MAX_SHARED_CHARS or (whole and whole in _same(shared)):
        shared = ""
    return Understanding(SPLIT, tuple(parts), shared, language, raw=raw)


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
    for _ in range(max(1, tries)):
        try:
            raw = chat(talk, SCHEMA if parts_wanted else DECISION_SCHEMA)
        except Exception as exc:
            last = Understanding(UNKNOWN, problem=f"the model failed: {str(exc)[:160]}")
            break
        last = read_answer(raw, text, parts_wanted=parts_wanted)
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
                                        if n in new)) for old in sorted(keep))
    agreed = proposal.shared if shared is None else _plain(shared)
    if len(agreed) > MAX_SHARED_CHARS:
        raise ValueError("what the parts share is too long")
    if _same(request) and _same(request) in _same(agreed):
        raise ValueError("what the parts share cannot be the whole request")
    return replace(proposal, parts=parts, shared=agreed, raw="")


def to_plan(text: str, proposal: Understanding) -> Plan:
    """The proposal as a plan of this package (tasks ``t0``, ``t1``…)."""
    if proposal.decision != SPLIT or not proposal.parts:
        raise ValueError("only a split has a plan")
    return Plan(prompt=text, tasks=[
        Task(task_id=f"t{i}", instruction=part.task,
             depends_on=tuple(f"t{n - 1}" for n in part.needs), kind="part")
        for i, part in enumerate(proposal.parts)])
