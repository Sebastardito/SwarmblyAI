"""Lists of species by group, threat category, place and altitude, from GBIF.

"Ten critically endangered amphibians of the Andes above 2000 m, in a table"
is not answered by reading pages: no page holds that exact list, and a small
model asked to assemble it from loose passages either refuses or invents
(8 Dec 2026). GBIF can answer it directly: its occurrence index is filtered
by taxon, IUCN Red List category, country or continent and elevation, and
counted by species. For each species found, GBIF also gives its family, its
common names, its Red List category and the elevations and countries of its
records.

Only the filters leave this computer (a taxon, a category, country codes, an
altitude range), never the question. The rows are data with their GBIF
links; the chat shows them as a table made by the program, and the model
writes the rest of the answer from them.
"""
from __future__ import annotations

import re
import threading
import urllib.parse
from typing import Any

from . import progress
from .engine.providers import USER_AGENT, _get

API = "https://api.gbif.org/v1/"

# Words for groups of organisms (es, en) and the GBIF name they stand for.
_TAXA = [
    (r"anfibios?|amphibians?", "Amphibia"),
    (r"ranas?|sapos?|frogs?|toads?|anuros?", "Anura"),
    (r"salamandras?|salamanders?|caudados?|newts?", "Caudata"),
    (r"cecilias?|caecilians?", "Gymnophiona"),
    (r"aves|p[aá]jaros?|birds?", "Aves"),
    (r"colibr[ií](?:es)?|hummingbirds?", "Trochilidae"),
    (r"loros?|guacamayos?|parrots?|macaws?", "Psittaciformes"),
    (r"mam[ií]feros?|mammals?", "Mammalia"),
    (r"murci[eé]lagos?|bats?", "Chiroptera"),
    (r"primates?|monos?|monkeys?", "Primates"),
    (r"roedores?|rodents?", "Rodentia"),
    (r"reptiles?", "Reptilia"),
    (r"tortugas?|turtles?|tortoises?", "Testudines"),
    (r"serpientes?|culebras?|snakes?", "Serpentes"),
    (r"lagartijas?|lagartos?|lizards?", "Squamata"),
    (r"peces|pez|fish(?:es)?", "Actinopterygii"),
    (r"tiburones?|rayas?|sharks?|rays?", "Elasmobranchii"),
    (r"insectos?|insects?", "Insecta"),
    (r"mariposas?|polillas?|butterfl(?:y|ies)|moths?", "Lepidoptera"),
    (r"escarabajos?|beetles?", "Coleoptera"),
    (r"abejas?|bees?", "Apoidea"),
    (r"ar[aá]cnidos?|ara[nñ]as?|spiders?|arachnids?", "Arachnida"),
    (r"moluscos?|caracoles?|molluscs?|mollusks?|snails?", "Mollusca"),
    (r"corales?|corals?", "Anthozoa"),
    (r"orqu[ií]deas?|orchids?", "Orchidaceae"),
    (r"cact[aá]ceas?|cactus|cacti", "Cactaceae"),
    (r"helechos?|ferns?", "Polypodiopsida"),
    (r"[aá]rboles|trees|plantas?|plants?|flora", "Plantae"),
    (r"hongos?|fungi|fungus", "Fungi"),
]
_TAXON_RE = [(re.compile(rf"\b(?:{words})\b", re.I), name) for words, name in _TAXA]
# rank and kingdom: "Amphibia" alone matches a class and a plant genus
_RANK = {"Amphibia": "CLASS", "Aves": "CLASS", "Mammalia": "CLASS", "Reptilia": "CLASS",
         "Actinopterygii": "CLASS", "Elasmobranchii": "CLASS", "Insecta": "CLASS", "Arachnida": "CLASS",
         "Anthozoa": "CLASS", "Polypodiopsida": "CLASS", "Anura": "ORDER", "Caudata": "ORDER",
         "Gymnophiona": "ORDER", "Psittaciformes": "ORDER", "Chiroptera": "ORDER", "Primates": "ORDER",
         "Rodentia": "ORDER", "Testudines": "ORDER", "Squamata": "ORDER", "Lepidoptera": "ORDER",
         "Coleoptera": "ORDER", "Serpentes": "SUBORDER", "Apoidea": "SUPERFAMILY", "Trochilidae": "FAMILY",
         "Orchidaceae": "FAMILY", "Cactaceae": "FAMILY", "Mollusca": "PHYLUM", "Plantae": "KINGDOM",
         "Fungi": "KINGDOM"}
_KINGDOM = {"Orchidaceae": "Plantae", "Cactaceae": "Plantae", "Polypodiopsida": "Plantae",
            "Plantae": None, "Fungi": None}

# IUCN Red List categories asked for. The colloquial "en peligro de
# extinción" / "endangered" covers the two highest threatened categories.
_CATEGORY = [
    (re.compile(r"peligro\s+cr[ií]tico|cr[ií]ticamente\s+amenazad|critically\s+endangered", re.I), ["CR"]),
    (re.compile(r"extintas?\s+en\s+(?:estado\s+)?silvestre|extinct\s+in\s+the\s+wild", re.I), ["EW"]),
    (re.compile(r"\bvulnerables?\b", re.I), ["VU"]),
    (re.compile(r"casi\s+amenazad|near\s+threatened", re.I), ["NT"]),
    (re.compile(r"amenazad[oa]s|threatened", re.I), ["CR", "EN", "VU"]),
    (re.compile(r"en\s+peligro|endangered", re.I), ["CR", "EN"]),
]
_IUCN_LONG = {"CR": "CRITICALLY_ENDANGERED", "EN": "ENDANGERED", "VU": "VULNERABLE",
              "NT": "NEAR_THREATENED", "EW": "EXTINCT_IN_THE_WILD"}

_LIST = re.compile(r"\b(lista|listado|list|cu[aá]les|qu[eé]|which|what|nombra|name|tabla|table|"
                   r"especies|species|ejemplos|examples|top|hay|there\s+are|are\s+there|that\s+are)\b", re.I)

# Places: ISO country codes, or a region as countries (+ a default altitude
# or a box), or a continent.
_COUNTRY = {
    "argentina": "AR", "bolivia": "BO", "brasil": "BR", "brazil": "BR", "chile": "CL",
    "colombia": "CO", "ecuador": "EC", "paraguay": "PY", "peru": "PE", "uruguay": "UY",
    "venezuela": "VE", "guyana": "GY", "surinam": "SR", "suriname": "SR",
    "mexico": "MX", "guatemala": "GT", "belice": "BZ", "belize": "BZ", "honduras": "HN",
    "el salvador": "SV", "nicaragua": "NI", "costa rica": "CR", "panama": "PA",
    "cuba": "CU", "jamaica": "JM", "haiti": "HT", "republica dominicana": "DO",
    "dominican republic": "DO", "puerto rico": "PR",
    "canada": "CA", "estados unidos": "US", "united states": "US",
    "espana": "ES", "spain": "ES", "portugal": "PT", "francia": "FR", "france": "FR",
    "italia": "IT", "italy": "IT", "alemania": "DE", "germany": "DE", "reino unido": "GB",
    "united kingdom": "GB", "inglaterra": "GB", "england": "GB", "escocia": "GB", "scotland": "GB",
    "grecia": "GR", "greece": "GR", "noruega": "NO", "norway": "NO", "suecia": "SE", "sweden": "SE",
    "finlandia": "FI", "finland": "FI", "polonia": "PL", "poland": "PL", "suiza": "CH",
    "switzerland": "CH", "austria": "AT", "irlanda": "IE", "ireland": "IE", "islandia": "IS",
    "iceland": "IS", "rusia": "RU", "russia": "RU", "turquia": "TR", "ucrania": "UA", "ukraine": "UA",
    "china": "CN", "japon": "JP", "japan": "JP", "india": "IN", "indonesia": "ID", "filipinas": "PH",
    "philippines": "PH", "malasia": "MY", "malaysia": "MY", "tailandia": "TH", "thailand": "TH",
    "vietnam": "VN", "nepal": "NP", "madagascar": "MG", "kenia": "KE", "kenya": "KE",
    "tanzania": "TZ", "sudafrica": "ZA", "south africa": "ZA", "etiopia": "ET", "ethiopia": "ET",
    "marruecos": "MA", "morocco": "MA", "egipto": "EG", "egypt": "EG", "nigeria": "NG",
    "australia": "AU", "nueva zelanda": "NZ", "new zealand": "NZ", "papua nueva guinea": "PG",
    "papua new guinea": "PG",
}
_REGION = {
    "andes": {"country": ["VE", "CO", "EC", "PE", "BO", "CL", "AR"], "min_elev": 1500},
    "amazonia": {"country": ["BR", "PE", "CO", "EC", "BO", "VE", "GY", "SR"], "max_elev": 1000},
    "amazon": {"country": ["BR", "PE", "CO", "EC", "BO", "VE", "GY", "SR"], "max_elev": 1000},
    "galapagos": {"country": ["EC"], "lon": "-92.5,-89", "lat": "-1.6,0.8"},
    "patagonia": {"country": ["AR", "CL"], "lat": "-56,-39"},
    "centroamerica": {"country": ["GT", "BZ", "SV", "HN", "NI", "CR", "PA"]},
    "central america": {"country": ["GT", "BZ", "SV", "HN", "NI", "CR", "PA"]},
    "caribe": {"country": ["CU", "DO", "HT", "JM", "PR", "BS", "TT", "BB", "LC", "GD", "VC", "AG", "DM", "KN"]},
    "caribbean": {"country": ["CU", "DO", "HT", "JM", "PR", "BS", "TT", "BB", "LC", "GD", "VC", "AG", "DM", "KN"]},
    "sudamerica": {"continent": "SOUTH_AMERICA"}, "south america": {"continent": "SOUTH_AMERICA"},
    "latinoamerica": {"continent": "SOUTH_AMERICA"}, "latin america": {"continent": "SOUTH_AMERICA"},
    "norteamerica": {"continent": "NORTH_AMERICA"}, "north america": {"continent": "NORTH_AMERICA"},
    "africa": {"continent": "AFRICA"}, "asia": {"continent": "ASIA"},
    "europa": {"continent": "EUROPE"}, "europe": {"continent": "EUROPE"},
    "oceania": {"continent": "OCEANIA"}, "antartida": {"continent": "ANTARCTICA"},
    "antarctica": {"continent": "ANTARCTICA"},
}

_NUM = r"(\d{1,2}(?:[.,]\d{3})+|\d{3,5})"
_UNIT = r"\s*(?:m\b|mts?\b|metros|meters|metres|msnm|m\s*s\.?\s*n\.?\s*m|m\.?\s*a\.?\s*s\.?\s*l)"
_ELEV_MIN = re.compile(r"(?:sobre|encima\s+de|por\s+encima\s+de|m[aá]s\s+de|desde|a\s+partir\s+de|"
                       r"above|over|higher\s+than|from)\s+(?:los\s+|las\s+)?" + _NUM + _UNIT, re.I)
_ELEV_MAX = re.compile(r"(?:bajo|debajo\s+de|por\s+debajo\s+de|menos\s+de|hasta|below|under|lower\s+than|"
                       r"up\s+to)\s+(?:los\s+|las\s+)?" + _NUM + _UNIT, re.I)
_ELEV_RANGE = re.compile(r"entre\s+(?:los\s+)?" + _NUM + r"\s*(?:m\b|metros)?\s+y\s+(?:los\s+)?" + _NUM + _UNIT
                         + r"|between\s+" + _NUM + r"\s*(?:m\b|meters|metres)?\s+and\s+" + _NUM + _UNIT, re.I)
_WORD_NUM = {"cinco": 5, "five": 5, "diez": 10, "ten": 10, "quince": 15, "fifteen": 15,
             "veinte": 20, "twenty": 20}
_COUNT = re.compile(r"\b(\d{1,2}|cinco|five|diez|ten|quince|fifteen|veinte|twenty)\s+(?:\w+\s+){0,2}?"
                    r"(?:especies|species|anfibios|aves|mam[ií]feros|reptiles|plantas|insectos|ranas|"
                    r"birds|amphibians|mammals|reptiles|plants|insects|frogs)\b", re.I)


def _fold(text: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower())
                   if not unicodedata.combining(c))


def _num(text: str) -> int:
    return int(re.sub(r"[.,]", "", text))


def parse(question: str) -> dict[str, Any] | None:
    """The filters a species-list question names, or None when it is not one."""
    q = question or ""
    taxa = [name for rx, name in _TAXON_RE if rx.search(q)]
    if not taxa or not _LIST.search(q):
        return None
    if "Plantae" in taxa and len(taxa) > 1:
        taxa.remove("Plantae")          # "plantas" with "orquídeas": the narrower group
    taxa = taxa[:3]                     # "mamíferos y aves": both
    categories: list[str] = []
    for rx, cats in _CATEGORY:
        if rx.search(q):
            categories = cats
            break
    folded = " " + " ".join(re.findall(r"[a-z]+", _fold(q))) + " "
    countries: list[str] = []
    region: dict[str, Any] = {}
    places: list[str] = []
    for name, code in sorted(_COUNTRY.items(), key=lambda kv: -len(kv[0])):
        if f" {name} " in folded and code not in countries:
            countries.append(code)
            places.append(name)
    for name, spec in _REGION.items():
        if f" {name} " in folded:
            places.append(name)
            region = spec
            break
    if not (categories or countries or region):
        return None
    out: dict[str, Any] = {"taxon": " + ".join(taxa), "taxa": taxa, "categories": categories,
                           "places": places, "assumptions": []}
    if region.get("continent") and not countries:
        out["continent"] = region["continent"]
    out["countries"] = countries or list(region.get("country") or [])
    if region.get("lat"):
        out["lat"] = region["lat"]
    if region.get("lon"):
        out["lon"] = region["lon"]
    lo = hi = None
    m = _ELEV_RANGE.search(q)
    if m:
        nums = [g for g in m.groups() if g]
        lo, hi = sorted((_num(nums[0]), _num(nums[1])))
    else:
        m1, m2 = _ELEV_MIN.search(q), _ELEV_MAX.search(q)
        lo = _num(m1.group(1)) if m1 else None
        hi = _num(m2.group(1)) if m2 else None
    if lo is None and hi is None and (region.get("min_elev") or region.get("max_elev")):
        lo, hi = region.get("min_elev"), region.get("max_elev")
        out["assumptions"].append("region_altitude")
    if lo is not None or hi is not None:
        out["elevation"] = [lo if lo is not None else -500, hi if hi is not None else 9000]
    m = _COUNT.search(q)
    n = 10
    if m:
        word = m.group(1).lower()
        n = _WORD_NUM.get(word) or int(word)
    out["n"] = max(1, min(int(n), 30))
    return out


_KEYS: dict[str, int | None] = {}
_KEYS_LOCK = threading.Lock()


def _taxon_key(name: str, fetch: Any, timeout: float) -> int | None:
    with _KEYS_LOCK:
        if name in _KEYS:
            return _KEYS[name]
    ask = {"name": name, "strict": "true"}
    if _RANK.get(name):
        ask["rank"] = _RANK[name]
    kingdom = _KINGDOM.get(name, "Animalia")
    if kingdom:
        ask["kingdom"] = kingdom
    data = fetch(API + "species/match?" + urllib.parse.urlencode(ask), timeout, USER_AGENT) or {}
    key = data.get("usageKey") if data.get("matchType") in ("EXACT", "FUZZY") else None
    with _KEYS_LOCK:
        _KEYS[name] = key
    return key


def _filters(query: dict[str, Any], taxon_keys: list[int]) -> list[tuple[str, str]]:
    params: list[tuple[str, str]] = [("taxonKey", str(k)) for k in taxon_keys]
    params += [("occurrenceStatus", "PRESENT"), ("hasGeospatialIssue", "false")]
    # wild records only: zoo and garden animals (living specimens) and fossils
    # put an African penguin among Canada's species
    for basis in ("HUMAN_OBSERVATION", "PRESERVED_SPECIMEN", "MACHINE_OBSERVATION", "MATERIAL_SAMPLE",
                  "OCCURRENCE", "OBSERVATION"):
        params.append(("basisOfRecord", basis))
    for c in query.get("categories") or []:
        params.append(("iucnRedListCategory", c))
    for c in query.get("countries") or []:
        params.append(("country", c))
    if query.get("continent"):
        params.append(("continent", query["continent"]))
    if query.get("elevation"):
        lo, hi = query["elevation"]
        params.append(("elevation", f"{lo},{hi}"))
    if query.get("lat"):
        params.append(("decimalLatitude", query["lat"]))
    if query.get("lon"):
        params.append(("decimalLongitude", query["lon"]))
    return params


def _web_link(params: list[tuple[str, str]]) -> str:
    """The same search on gbif.org, for the user to check."""
    names = {"taxonKey": "taxon_key", "iucnRedListCategory": "iucn_red_list_category",
             "country": "country", "continent": "continent", "elevation": "elevation",
             "decimalLatitude": "decimal_latitude", "decimalLongitude": "decimal_longitude",
             "occurrenceStatus": "occurrence_status", "basisOfRecord": "basis_of_record"}
    web = [(names[k], v) for k, v in params if k in names]
    return "https://www.gbif.org/occurrence/search?" + urllib.parse.urlencode(web)


def _percentile(pairs: list[tuple[float, int]], q: float) -> float | None:
    total = sum(c for _, c in pairs)
    if not total:
        return None
    seen = 0
    for value, count in sorted(pairs):
        seen += count
        if seen >= q * total:
            return value
    return sorted(pairs)[-1][0]


def _species(key: int, params: list[tuple[str, str]], lang: str, fetch: Any,
             timeout: float) -> dict[str, Any]:
    info = fetch(API + f"species/{key}", timeout, USER_AGENT) or {}
    row: dict[str, Any] = {"key": key, "name": info.get("canonicalName") or info.get("scientificName") or str(key),
                           "authorship": (info.get("authorship") or "").strip(),
                           "family": info.get("family") or "", "order": info.get("order") or "",
                           "url": f"https://www.gbif.org/species/{key}"}
    try:
        names = (fetch(API + f"species/{key}/vernacularNames?limit=100", timeout, USER_AGENT) or {}).get("results") or []
        want = {"es": ("spa", "es"), "en": ("eng", "en")}.get(lang, ("eng", "en"))
        pick = [n["vernacularName"] for n in names if str(n.get("language") or "").lower() in want]
        if not pick and lang != "en":
            pick = [n["vernacularName"] for n in names if str(n.get("language") or "").lower() in ("eng", "en")]
        if pick:
            row["vernacular"] = sorted(set(pick), key=lambda s: (len(s), s))[0]
    except Exception:
        pass
    try:
        red = fetch(API + f"species/{key}/iucnRedListCategory", timeout, USER_AGENT) or {}
        if red.get("code"):
            row["iucn"] = red["code"]
    except Exception:
        pass
    try:
        own = [(k, v) for k, v in params if k != "taxonKey"] + [("taxonKey", str(key)), ("limit", "0"),
                                                                  ("facet", "elevation"), ("facet", "country"),
                                                                  ("facetLimit", "300")]
        data = fetch(API + "occurrence/search?" + urllib.parse.urlencode(own), timeout, USER_AGENT) or {}
        row["records"] = int(data.get("count") or 0)
        for facet in data.get("facets") or []:
            counts = facet.get("counts") or []
            if facet.get("field") == "COUNTRY":
                row["countries"] = [c["name"] for c in counts[:8]]
            elif facet.get("field") == "ELEVATION":
                pairs = []
                for c in counts:
                    try:
                        pairs.append((float(c["name"]), int(c["count"])))
                    except (TypeError, ValueError):
                        continue
                if pairs:
                    row["elev_low"] = round(_percentile(pairs, 0.05) or 0)
                    row["elev_mid"] = round(_percentile(pairs, 0.5) or 0)
                    row["elev_high"] = round(_percentile(pairs, 0.95) or 0)
    except Exception:
        pass
    return row


def run(query: dict[str, Any], lang: str = "es", fetch: Any = None, timeout: float = 10.0) -> dict[str, Any]:
    """The species GBIF holds for ``query``, most recorded first, with details."""
    fetch = fetch or _get
    st = progress.step("species.query", taxon=query.get("taxon"), places=", ".join(query.get("places") or []))
    out: dict[str, Any] = {"query": query, "rows": [], "lang": lang}
    try:
        keys_t = [k for k in (_taxon_key(t, fetch, timeout) for t in query.get("taxa") or [query["taxon"]]) if k]
        if not keys_t:
            out["error"] = "taxon_not_found"
            st.fail(error="taxon_not_found")
            return out
        params = _filters(query, keys_t)
        out["gbif_search"] = _web_link(params)
        n = int(query.get("n") or 10)
        data = fetch(API + "occurrence/search?" + urllib.parse.urlencode(
            params + [("limit", "0"), ("facet", "speciesKey"), ("facetLimit", str(n + 5))]),
            timeout, USER_AGENT) or {}
        out["records"] = int(data.get("count") or 0)
        keys: list[int] = []
        for facet in data.get("facets") or []:
            if facet.get("field") == "SPECIES_KEY":
                keys = [int(c["name"]) for c in facet.get("counts") or []]
        st.update(taxon=query.get("taxon"), found=len(keys))
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [progress.submit(pool, _species, k, params, lang, fetch, timeout) for k in keys[:n + 5]]
            rows = []
            for fut in futures:
                try:
                    rows.append(fut.result())
                except Exception:
                    continue
        # a species seen two or three times is a vagrant or an error, not part of the place's fauna
        # (also 1% of the most recorded species: vagrants and zoo animals)
        top = max((int(r.get("records") or 0) for r in rows), default=0)
        floor = max(3, int(top * 0.01))
        kept = [r for r in rows if int(r.get("records") or 0) >= floor]
        out["omitted_rare"] = len(rows) - len(kept)
        rows = kept
        if query.get("categories"):
            # a species whose own category is not the one asked for (its
            # records carried an older one) is left out
            rows = [r for r in rows if not r.get("iucn") or r["iucn"] in query["categories"]]
        out["rows"] = rows[:n]
        st.done(taxon=query.get("taxon"), found=len(out["rows"]), records=out["records"])
    except Exception as exc:
        out["error"] = type(exc).__name__
        st.fail(error=out["error"])
    return out


_IUCN_NAME = {"es": {"CR": "en peligro crítico", "EN": "en peligro", "VU": "vulnerable", "NT": "casi amenazada",
                     "LC": "preocupación menor", "DD": "datos insuficientes", "EW": "extinta en estado silvestre",
                     "EX": "extinta", "NE": "no evaluada"},
              "en": {"CR": "critically endangered", "EN": "endangered", "VU": "vulnerable", "NT": "near threatened",
                     "LC": "least concern", "DD": "data deficient", "EW": "extinct in the wild", "EX": "extinct",
                     "NE": "not evaluated"}}


def as_results(result: dict[str, Any], lang: str) -> list[dict[str, Any]]:
    """The rows as search results, so the model cites them like any other."""
    es = lang == "es"
    names = _IUCN_NAME["es" if es else "en"]
    hits = []
    for r in result.get("rows") or []:
        facts = []
        if r.get("vernacular"):
            facts.append(("nombre común: " if es else "common name: ") + r["vernacular"])
        if r.get("family"):
            facts.append(("familia " if es else "family ") + r["family"] + (f" ({r['order']})" if r.get("order") else ""))
        if r.get("iucn"):
            facts.append(f"UICN {r['iucn']} ({names.get(r['iucn'], r['iucn'])})" if es
                         else f"IUCN {r['iucn']} ({names.get(r['iucn'], r['iucn'])})")
        if r.get("countries"):
            facts.append(("países de los registros: " if es else "countries of the records: ") + ", ".join(r["countries"]))
        if r.get("elev_low") is not None:
            facts.append((f"altitud de los registros {r['elev_low']}–{r['elev_high']} m (mediana {r['elev_mid']} m)"
                          if es else f"altitude of the records {r['elev_low']}–{r['elev_high']} m (median {r['elev_mid']} m)"))
        if r.get("records"):
            facts.append((f"{r['records']} registros en GBIF con estos filtros" if es
                          else f"{r['records']} GBIF records with these filters"))
        hits.append({"provider": "gbif", "title": r["name"] + (f" {r['authorship']}" if r.get("authorship") else ""),
                     "authors": "", "year": "", "source": "GBIF", "url": r["url"],
                     "snippet": "; ".join(facts), "gbif_row": True})
    return hits


def block_note(result: dict[str, Any], lang: str) -> str:
    """How the list was made, for the prompt (the table itself is shown by the program)."""
    q = result.get("query") or {}
    es = lang == "es"
    bits = [q.get("taxon", "")]
    if q.get("categories"):
        bits.append(("UICN " if es else "IUCN ") + "/".join(q["categories"]))
    if q.get("countries"):
        bits.append(("países " if es else "countries ") + ", ".join(q["countries"]))
    if q.get("continent"):
        bits.append(q["continent"].replace("_", " ").title())
    if q.get("elevation"):
        lo, hi = q["elevation"]
        span = f"≥ {lo} m" if hi >= 9000 else f"≤ {hi} m" if lo <= -500 else f"{lo}–{hi} m"
        bits.append(("altitud " if es else "altitude ") + span)
    if es:
        return ("Las especies de los resultados con fuente GBIF salen de los registros de GBIF filtrados por: "
                + "; ".join(b for b in bits if b) + ". Están ordenadas por número de registros. Son la lista "
                "pedida: el programa ya muestra al usuario una tabla con ellas debajo de tu respuesta, así que "
                "no la copies entera; nómbralas con su etiqueta si las comentas, no añadas especies que no estén "
                "en ella y usa las demás fuentes para lo demás que se pidió (por ejemplo, políticas de conservación).")
    return ("The results whose source is GBIF come from GBIF records filtered by: " + "; ".join(b for b in bits if b)
            + ". They are ordered by number of records. They are the list asked for: the program already shows "
            "the user a table of them under your answer, so do not copy it whole; name them with their label if "
            "you comment on them, add no species that is not there, and use the other sources for the rest of "
            "what was asked (for instance, conservation policies).")
