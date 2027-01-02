"""Dated facts about the subject of a part, in any language (0.11.0b4).

The local model names what each part of a request asks about («Kenia», «铜»).
This module asks Wikidata for that entity and keeps the statements whose
*property name*, written by Wikidata in the language of the request, is in the
part: «población» for «la capital y la población de Kenia»,
«熔点» for «铜的熔点是多少». So no word list decides what a question is about, and
a language needs no work here. Each fact carries the date the source gives it:
a model cannot know that its figure is ten years old.

Only the name leaves this computer, after the yes that covers it. Everything
else asked for are identifiers the source itself returned.
"""

from __future__ import annotations

import re
import time
import unicodedata
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, Callable

from .evidence import _http_get_json

API = "https://www.wikidata.org/w/api.php"
AGENT = "SwarmblyApp (https://github.com/Sebastardito/SwarmblyApp)"
MAX_FACTS = 6
MAX_SUBJECTS = 12
STEM = 6                            # «poblaciones» and «población» share it
_USED = ("quantity", "wikibase-item", "time", "string", "monolingualtext")
# Names of a property in a language, its label first and then its aliases
# («population», «number of inhabitants»): the same for every subject.
_NAMES: dict[tuple[str, str], list[str]] = {}
_HAN = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
# Wikidata writes the unit as an entity; these are the same in every language.
_SYMBOL = {"Q25267": "°C", "Q42289": "°F", "Q11579": "K", "Q712226": "km²", "Q11573": "m",
           "Q828224": "km", "Q11570": "kg", "Q199": "", "1": ""}


def _fold(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text.casefold())
                   if not unicodedata.combining(ch))


def _stems(text: str) -> set[str]:
    """Word beginnings; pairs of characters where words are not separated."""
    out: set[str] = set()
    for word in re.findall(r"[^\W\d_]+", _fold(text)):
        if _HAN.search(word):
            out |= {word[i:i + 2] for i in range(len(word) - 1)} or {word}
        elif len(word) >= 3:
            out.add(word[:STEM])
    return out


@dataclass
class Sheet:
    """What the source says of one subject."""

    name: str
    title: str
    url: str
    facts: list[dict[str, str]] = field(default_factory=list)

    def lines(self) -> list[str]:
        return [f"{f['label']}: {f['value']}" + (f" ({f['date']})" if f["date"] else "")
                for f in self.facts]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "title": self.title, "url": self.url,
                "provider": "wikidata", "facts": list(self.facts)}


class Wikidata:
    def __init__(self, lang: str, timeout_s: float = 12.0,
                 fetch: Callable[[str, float, str], Any] | None = None):
        self.lang, self.timeout_s = lang, timeout_s
        self.fetch = fetch or _http_get_json

    def _get(self, **params: str) -> dict[str, Any]:
        url = API + "?" + urllib.parse.urlencode({"format": "json", **params})
        for wait in (1.0, 2.5, None):
            try:
                return self.fetch(url, self.timeout_s, AGENT) or {}
            except urllib.error.HTTPError as exc:
                if exc.code != 429 or wait is None:     # «too many requests»
                    raise
                time.sleep(wait)
        return {}

    def _labels(self, ids: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(ids), 50):
            found = self._get(action="wbgetentities", ids="|".join(ids[i:i + 50]),
                              props="labels", languages=f"{self.lang}|en").get("entities") or {}
            for key, entity in found.items():
                labels = entity.get("labels") or {}
                label = labels.get(self.lang) or labels.get("en") or {}
                out[key] = str(label.get("value") or "")
        return out

    def _properties(self, ids: list[str]) -> dict[str, list[str]]:
        new = [i for i in ids if (self.lang, i) not in _NAMES]
        for i in range(0, len(new), 50):
            found = self._get(action="wbgetentities", ids="|".join(new[i:i + 50]),
                              props="labels|aliases", languages=f"{self.lang}|en"
                              ).get("entities") or {}
            for key, entity in found.items():
                labels, aliases = entity.get("labels") or {}, entity.get("aliases") or {}
                code = self.lang if self.lang in labels else "en"
                names = [str((labels.get(code) or {}).get("value") or "")]
                names += [str(a.get("value") or "") for a in aliases.get(code) or []]
                _NAMES[self.lang, key] = [n for n in names if n]
        return {i: _NAMES.get((self.lang, i)) or [] for i in ids}

    def _find(self, name: str) -> str:
        found = self._get(action="wbsearchentities", search=name, language=self.lang,
                          uselang=self.lang, limit="1", type="item").get("search") or []
        return str(found[0].get("id") or "") if found else ""

    def sheets(self, asked: dict[int, tuple[str, str]]) -> dict[int, Sheet]:
        """A sheet per number of ``asked`` (subject, question). The subjects are
        read together: a handful of requests, whatever their number."""
        ids = {name: self._find(name) for name in dict.fromkeys(n for n, _q in asked.values())}
        known = [qid for qid in dict.fromkeys(ids.values()) if qid]
        entities: dict[str, Any] = {}
        for i in range(0, len(known), 6):           # a country is about 1 MB
            entities.update(self._get(action="wbgetentities", ids="|".join(known[i:i + 6]),
                                      props="claims|labels", languages=f"{self.lang}|en")
                            .get("entities") or {})
        claims = {qid: {p: rows for p, rows in (e.get("claims") or {}).items()
                        if rows and (rows[0].get("mainsnak") or {}).get("datatype") in _USED}
                  for qid, e in entities.items()}
        labels = self._properties(sorted({p for rows in claims.values() for p in rows}))
        out: dict[int, Sheet] = {}
        pending: set[str] = set()
        for number, (name, question) in asked.items():
            qid = ids.get(name) or ""
            facts = []
            for prop, called in _asked_for(claims.get(qid) or {}, labels, name, question):
                for row in _current(claims[qid][prop]):
                    value, more = _value(row)
                    if value:
                        pending |= set(more)
                        facts.append({"label": called, "value": value, "date": _date(row)})
            if facts:
                label = entities[qid].get("labels") or {}
                title = (label.get(self.lang) or label.get("en") or {}).get("value") or name
                out[number] = Sheet(name, str(title), f"https://www.wikidata.org/wiki/{qid}", facts)
        names = self._labels(sorted(pending)) if pending else {}
        for sheet in out.values():
            for fact in sheet.facts:
                fact["value"] = re.sub(r"\bQ\d+\b", lambda m: names.get(m.group(0))
                                       or m.group(0), fact["value"]).strip()
        return out


def _asked_for(claims: dict[str, Any], names: dict[str, list[str]], name: str,
               question: str) -> list[tuple[str, str]]:
    """The properties one of whose names is whole in the question, and it. «Population»
    is asked for; «rural population» is not."""
    asked = _stems(question) - _stems(name)     # its own name says nothing
    found = []
    for prop in claims:
        whole = [(len(_stems(n)), -i, n) for i, n in enumerate(names.get(prop) or [])
                 if _stems(n) and _stems(n) <= asked]
        if whole:
            size, _order, called = max(whole)
            found.append((-size, int(prop[1:]), prop, called))
    return [(prop, called) for _size, _number, prop, called in sorted(found)][:MAX_FACTS]


def _date(row: dict[str, Any]) -> str:
    """The year a statement is about («point in time»)."""
    for when in (row.get("qualifiers") or {}).get("P585") or []:
        value = ((when.get("datavalue") or {}).get("value") or {})
        return str(value.get("time") or "")[1:5]
    return ""


def _current(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The statement in force: not deprecated, not ended, the newest. Undated
    ones of the best rank are all given (three official languages)."""
    live = [r for r in rows if r.get("rank") != "deprecated"
            and (r.get("mainsnak") or {}).get("snaktype") == "value"
            and "P582" not in (r.get("qualifiers") or {})]
    dated = sorted((r for r in live if _date(r)), key=_date, reverse=True)
    return dated[:1] or ([r for r in live if r.get("rank") == "preferred"] or live)[:3]


def _value(row: dict[str, Any]) -> tuple[str, list[str]]:
    """The value as text, and the identifiers whose names are still needed."""
    value = ((row.get("mainsnak") or {}).get("datavalue") or {}).get("value")
    if isinstance(value, str):
        return value[:120], []
    if not isinstance(value, dict):
        return "", []
    if "amount" in value:
        unit = str(value.get("unit") or "1").rsplit("/", 1)[-1]
        amount = str(value["amount"]).lstrip("+")
        if unit in _SYMBOL:
            return f"{amount} {_SYMBOL[unit]}".strip(), []
        return f"{amount} {unit}", [unit]
    if "time" in value:
        text = str(value["time"])
        precision = int(value.get("precision") or 9)
        if precision < 9:
            return "", []
        return text[1:5] if precision == 9 else text[1:8] if precision == 10 else text[1:11], []
    if "id" in value:
        return str(value["id"]), [str(value["id"])]
    return str(value.get("text") or "")[:120], []


def wanted(proposal: Any) -> list[str]:
    """The names that would be looked up, for the card."""
    return list(dict.fromkeys(p.about for p in proposal.parts if p.about))[:MAX_SUBJECTS]


def gather(proposal: Any, lang: str, *, timeout_s: float = 12.0,
           fetch: Callable[[str, float, str], Any] | None = None
           ) -> tuple[dict[int, Sheet], dict[str, Any]]:
    """A sheet per part number, and the report of what was asked and found."""
    names = wanted(proposal)
    errors, sheets = [], {}
    try:
        sheets = Wikidata(lang, timeout_s, fetch).sheets(
            {n: (p.about, p.task) for n, p in enumerate(proposal.parts, 1) if p.about in names})
    except Exception as exc:            # no network, a refusal: the parts go without facts
        errors.append(type(exc).__name__)
    return sheets, {"provider": "wikidata", "lang": lang, "queried": names,
                    "used": len(sheets), "errors": errors,
                    "sources": [{"item": s.name, "title": s.title, "url": s.url,
                                 "query": s.name, "provider": "wikidata"}
                                for _n, s in sorted(sheets.items())]}


def block(sheet: Sheet) -> str:
    """The facts as they go with a part. Symbols, so that it reads in any language."""
    return f"FACTS · Wikidata · {sheet.title}\n" + "\n".join(f"- {x}" for x in sheet.lines())
