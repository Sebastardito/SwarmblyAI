"""Scientific names of an answer, checked in GBIF.

A small model asked for "ten critically endangered species" can write a name
that does not exist, or a real one with the wrong status (7 Dec 2026). When
the user approved an online search for the question, the binomials of the
answer are looked up in GBIF's backbone taxonomy, with the IUCN Red List
category GBIF holds for them. Only the names are sent. Nothing in the
answer is changed: a box under it says what was found.
"""
from __future__ import annotations

import urllib.parse
from typing import Any

from . import progress
from .engine.providers import USER_AGENT, _get

_IUCN = {"EX": "extinct", "EW": "extinct_in_the_wild", "CR": "critically_endangered",
         "EN": "endangered", "VU": "vulnerable", "NT": "near_threatened",
         "LC": "least_concern", "DD": "data_deficient", "NE": "not_evaluated"}


def _match(name: str, fetch: Any, timeout: float) -> dict[str, Any]:
    data = fetch("https://api.gbif.org/v1/species/match?" + urllib.parse.urlencode(
        {"name": name, "strict": "true"}), timeout, USER_AGENT) or {}
    out: dict[str, Any] = {"name": name, "found": False}
    match = str(data.get("matchType") or "")
    if match in ("EXACT", "FUZZY") and data.get("usageKey") and data.get("rank") in ("SPECIES", "SUBSPECIES"):
        out.update(found=True, match=match.lower(),
                   accepted=str(data.get("species") or data.get("canonicalName") or ""),
                   status=str(data.get("status") or "").lower(),
                   kingdom=str(data.get("kingdom") or ""), cls=str(data.get("class") or ""),
                   url=f"https://www.gbif.org/species/{data['usageKey']}")
        key = data.get("acceptedUsageKey") or data["usageKey"]
        try:
            red = fetch(f"https://api.gbif.org/v1/species/{int(key)}/iucnRedListCategory",
                        timeout, USER_AGENT) or {}
            code = str(red.get("code") or "")
            if code in _IUCN:
                out["iucn"] = code
        except Exception:
            pass
    return out


def check(answer: str, fetch: Any = None, timeout: float = 8.0, limit: int = 15,
          private: str = "", public: str = "") -> list[dict[str, Any]]:
    """Look the answer's species names up in GBIF.

    A name found in ``private`` (the user's documents and conversation) and
    not in ``public`` (the approved query and its results) may be an
    unpublished one: it is not sent.
    """
    from .web_search import _binomial_names
    names = []
    for n in _binomial_names(answer or "", include_genera=False):
        n = " ".join(n.split()[:2])
        if n not in names:
            names.append(n)
    inside, outside = " ".join(private.split()).lower(), " ".join(public.split()).lower()
    names = [n for n in names if n.lower() not in inside or n.lower() in outside][:limit]
    if not names:
        return []
    fetch = fetch or _get
    st = progress.step("species.check", names=len(names))
    from concurrent.futures import ThreadPoolExecutor
    out: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [progress.submit(pool, _match, n, fetch, timeout) for n in names]
        for n, fut in zip(names, futures):
            try:
                out.append(fut.result())
            except Exception as exc:
                out.append({"name": n, "found": None, "error": type(exc).__name__})
    st.done(names=len(names), found=sum(1 for r in out if r.get("found")),
            missing=sum(1 for r in out if r.get("found") is False))
    return out
