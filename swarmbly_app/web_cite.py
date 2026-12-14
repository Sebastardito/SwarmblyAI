"""Answers built from an approved online search: labels, advice, categories.

The golden set of 14 December 2026 (App 0.9.0b1) found three faults in the
answers a small model wrote from an approved search:

* with 9–12 results in the prompt, the answer cited none of them (no [W1]…);
* it ended with "te recomiendo buscar en línea o consultar fuentes oficiales"
  right after the search the user had approved;
* a table of "critically endangered" species mixed in species that GBIF lists
  as endangered, vulnerable or least concern, while the App's own species
  check had already looked each name up.

Each remedy here is a pure function, switched by its own ``web.*`` setting in
``chat.py``: a one-shot regeneration with the citation rule next to the
question (``cite_retry``), labels attached by code to sentences that share
enough words with one result (``cite_by_code``), the advice sentences removed
(``no_search_advice``) and table rows whose GBIF category is not the one the
question asked for dropped or marked (``category_rows``). Nothing here sends
anything anywhere.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

_W_LABEL = re.compile(r"\[W\d+")
_ANY_LABEL = re.compile(r"\[(?:W\d+|D\d+[^\]]{0,40}|\d+)\]")
_BINOMIAL = re.compile(r"\b([A-Z][a-z]{2,})\s+([a-z]{3,})\b")
_STOP = set("""
a al algo ante con contra de del desde donde durante el ella ellas ellos en entre era es esa
ese eso esta este esto estos estas fue han hay la las le les lo los mas muy no nos o otra otro
para pero por que se ser sin sobre son su sus tambien tiene tienen un una uno unos unas y ya
como cual cuales cuando segun segun parte entre especie especies informacion datos
the and for with from that this these those are was were has have its into their which about
also more than such other species information data been being over under between
""".split())

CITE_RULE = {
    "es": ("Responde con lo que dicen los resultados de la búsqueda en línea de arriba y pon la "
           "etiqueta del resultado ([W1], [W2]…) junto a cada dato que tomes de él. La búsqueda ya "
           "se hizo: no recomiendes buscar en línea ni consultar otras fuentes."),
    "en": ("Answer with what the online search results above say and put the result's label "
           "([W1], [W2]…) next to each fact you take from it. The search has already been done: do "
           "not recommend searching online or consulting other sources."),
}

NO_ADVICE_RULE = {
    "es": ("La búsqueda en línea ya se hizo con el permiso del usuario: no termines recomendando "
           "buscar en internet ni consultar fuentes oficiales; di qué encontraste y qué no."),
    "en": ("The online search has already been done with the user's permission: do not end by "
           "recommending an internet search or official sources; say what was found and what was not."),
}

# A sentence that sends the user off to search for himself (es / en).
_ADVICE = re.compile(
    r"(te\s+recomiendo|le\s+recomiendo|se\s+recomienda|recomiendo|te\s+sugiero|le\s+sugiero|sugiero|"
    r"es\s+recomendable|conviene|puedes|podr[ií]as|deber[ií]as|te\s+invito\s+a|i\s+recommend|"
    r"we\s+recommend|it\s+is\s+recommended|you\s+(?:can|could|should|may\s+want\s+to)|consider)"
    r"[^.!?\n]{0,60}?"
    r"(buscar\s+en\s+(?:l[ií]nea|internet|la\s+web)|realizar\s+una\s+b[uú]squeda|hacer\s+una\s+b[uú]squeda|"
    r"consultar\s+(?:las?\s+|otras?\s+|directamente\s+)?(?:fuentes|sitios|p[aá]ginas|bases\s+de\s+datos)"
    r"(?:\s+(?:oficiales|actualizad\w+|especializad\w+|confiables|fiables))?|"
    r"consultar\s+(?:el|la|los|las)\s+(?:sitio|p[aá]gina|ministerio|lista\s+roja|uicn|iucn|gbif)|"
    r"search\s+online|search\s+the\s+(?:web|internet)|consult(?:ing)?\s+(?:official|other|up-to-date)\s+sources|"
    r"check(?:ing)?\s+(?:official|other)\s+sources)",
    re.I)

_CATEGORY_ASKED = [
    ("CR", re.compile(r"peligro\s+cr[ií]tico|cr[ií]ticamente\s+amenazad|critically\s+endangered|"
                      r"\b(?-i:CR)\b", re.I)),
]

_CATEGORY_NAME = {
    "es": {"CR": "en peligro crítico", "EN": "en peligro", "VU": "vulnerable",
           "NT": "casi amenazada", "LC": "preocupación menor", "DD": "datos insuficientes",
           "EX": "extinta", "EW": "extinta en estado silvestre", "NE": "no evaluada"},
    "en": {"CR": "critically endangered", "EN": "endangered", "VU": "vulnerable",
           "NT": "near threatened", "LC": "least concern", "DD": "data deficient",
           "EX": "extinct", "EW": "extinct in the wild", "NE": "not evaluated"},
}


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFKD", str(text or "")).lower()
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", _fold(text)) if w not in _STOP}


def has_web_labels(text: str) -> bool:
    return bool(_W_LABEL.search(text or ""))


def _result_text(hit: dict[str, Any]) -> str:
    parts = [str(hit.get("title") or ""), str(hit.get("snippet") or "")]
    parts += [str(p) for p in hit.get("passages") or []]
    return " ".join(parts)


def _split_code(text: str) -> list[tuple[bool, str]]:
    """(is_code, chunk) pieces: fenced code is never touched."""
    out: list[tuple[bool, str]] = []
    pos = 0
    for m in re.finditer(r"```.*?```", text, re.S):
        out.append((False, text[pos:m.start()]))
        out.append((True, m.group(0)))
        pos = m.end()
    out.append((False, text[pos:]))
    return out


def _best_label(chunk: str, results: list[tuple[str, set[str], str]], table_row: bool) -> str:
    """The one result a sentence or row rests on, or '' when none is clear."""
    words = _words(chunk)
    if not words:
        return ""
    names = {f"{g.lower()} {s}" for g, s in _BINOMIAL.findall(re.sub(r"[*_`]", "", chunk))}
    scored = []
    for label, rwords, rtext in results:
        if names and any(n in rtext for n in names):
            scored.append((100 + len(words & rwords), label))
            continue
        overlap = len(words & rwords)
        need = 2 if table_row else 3
        if overlap >= need and overlap / len(words) >= (0.5 if table_row else 0.3):
            scored.append((overlap, label))
    if not scored:
        return ""
    scored.sort(key=lambda x: -x[0])
    # two results equally good: no label rather than a guess
    if len(scored) > 1 and scored[0][0] == scored[1][0] and scored[0][0] < 100:
        return ""
    return scored[0][1]


def attach_labels(answer: str, hits: list[dict[str, Any]]) -> tuple[str, list[dict[str, str]]]:
    """Add [Wn] to prose sentences and table rows that clearly rest on one
    result. Never a label that is not a result of this search; a sentence that
    already carries any label is left as it is."""
    results = []
    for h in hits or []:
        label = str(h.get("label") or "")
        if not re.fullmatch(r"W\d+", label) or h.get("used") is False:
            continue
        rtext = _result_text(h)
        results.append((label, _words(rtext), _fold(rtext)))
    if not results or not answer:
        return answer, []
    added: list[dict[str, str]] = []
    pieces: list[str] = []
    for is_code, chunk in _split_code(answer):
        if is_code:
            pieces.append(chunk)
            continue
        lines = []
        for line in chunk.split("\n"):
            stripped = line.strip()
            if stripped.startswith("|"):
                cells = stripped.strip("|").split("|")
                if (all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in cells)
                        or _ANY_LABEL.search(line)):
                    lines.append(line)
                    continue
                label = _best_label(stripped, results, table_row=True)
                if label:
                    end = line.rstrip()
                    cut = end.rfind("|")
                    line = end[:cut].rstrip() + f" [{label}] " + end[cut:] if cut > 0 else end + f" [{label}]"
                    added.append({"label": label, "text": stripped[:80]})
                lines.append(line)
                continue
            if not stripped or stripped.startswith("#"):
                lines.append(line)
                continue
            parts = re.split(r"(?<=[.!?])(\s+)", line)
            rebuilt = []
            for part in parts:
                sentence = part.strip()
                if (len(sentence.split()) < 6 or _ANY_LABEL.search(sentence)):
                    rebuilt.append(part)
                    continue
                label = _best_label(sentence, results, table_row=False)
                if not label:
                    rebuilt.append(part)
                    continue
                m = re.search(r"([.!?])\s*$", part)
                part = (part[:m.start()] + f" [{label}]" + part[m.start():]) if m else part + f" [{label}]"
                added.append({"label": label, "text": sentence[:80]})
                rebuilt.append(part)
            lines.append("".join(rebuilt))
        pieces.append("\n".join(lines))
    return "".join(pieces), added


def drop_search_advice(answer: str) -> tuple[str, list[str]]:
    """Remove the sentences that tell the user to search for himself."""
    removed: list[str] = []
    pieces = []
    for is_code, chunk in _split_code(answer or ""):
        if is_code:
            pieces.append(chunk)
            continue
        lines = []
        for line in chunk.split("\n"):
            if line.strip().startswith("|"):
                lines.append(line)
                continue
            parts = re.split(r"(?<=[.!?])\s+", line)
            keep = [p for p in parts if not (_ADVICE.search(_fold(p)) and not _W_LABEL.search(p))]
            if len(keep) == len(parts):
                lines.append(line)
                continue
            removed += [p.strip() for p in parts if p not in keep]
            new = " ".join(p for p in keep if p.strip())
            if new.strip():
                lines.append(new)              # else the whole line was advice
        pieces.append("\n".join(lines))
    text = "".join(pieces)
    if removed:
        text = re.sub(r"\n{3,}", "\n\n", text).rstrip() + ("\n" if (answer or "").endswith("\n") else "")
    return text, removed


def asked_category(question: str) -> str:
    for code, rx in _CATEGORY_ASKED:
        if rx.search(question or ""):
            return code
    return ""


def category_rows(answer: str, question: str, checked: list[dict[str, Any]],
                  lang: str, mode: str = "drop") -> tuple[str, dict[str, Any] | None]:
    """Rows of the answer's table whose species GBIF places in another IUCN
    category than the one asked for. ``mode`` "drop" removes them (or marks
    them when every row would go), "mark" adds GBIF's category to the row."""
    wanted = asked_category(question)
    if not wanted or mode not in ("drop", "mark") or not checked or "|" not in (answer or ""):
        return answer, None
    status: dict[str, str] = {}
    for r in checked:
        if r.get("found") and r.get("iucn"):
            for name in (r.get("name"), r.get("accepted")):
                if name:
                    status[" ".join(str(name).split()[:2]).lower()] = str(r["iucn"])
    lines = (answer or "").split("\n")
    rows = []
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|") or all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in s.strip("|").split("|")):
            continue
        names = [f"{g} {sp}".lower() for g, sp in _BINOMIAL.findall(re.sub(r"[*_`]", "", s))]
        code = next((status[n] for n in names if n in status), "")
        if code and code != wanted:
            rows.append((i, names[0], code))
    if not rows:
        return answer, None
    data_rows = [i for i, line in enumerate(lines) if line.strip().startswith("|")]
    # the header and separator are rows too: a table keeps at least one data row
    data_left = len(data_rows) - 2 - len(rows)
    effective = mode if (mode == "mark" or data_left >= 1) else "mark"
    names_ = _CATEGORY_NAME.get(lang, _CATEGORY_NAME["en"])
    if effective == "drop":
        drop = {i for i, _, _ in rows}
        lines = [line for i, line in enumerate(lines) if i not in drop]
    else:
        for i, _, code in rows:
            end = lines[i].rstrip()
            cut = end.rfind("|")
            tag = f" (GBIF: {code})"
            lines[i] = end[:cut].rstrip() + tag + " " + end[cut:] if cut > 0 else end + tag
    listed = ", ".join(f"*{n[:1].upper() + n[1:]}* ({names_.get(c, c)})" for _, n, c in rows)
    if lang == "es":
        verb = "Quité" if effective == "drop" else "Marqué"
        note = (f"{verb} {len(rows)} fila(s) cuya categoría en la Lista Roja según GBIF no es "
                f"«{names_[wanted]}»: {listed}.")
    else:
        verb = "Removed" if effective == "drop" else "Marked"
        note = (f"{verb} {len(rows)} row(s) whose Red List category in GBIF is not "
                f"\"{names_[wanted]}\": {listed}.")
    text = "\n".join(lines).rstrip() + "\n\n" + note
    return text, {"asked": wanted, "mode": effective,
                  "rows": [{"name": n, "iucn": c} for _, n, c in rows]}
