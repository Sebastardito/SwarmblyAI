#!/usr/bin/env python3
"""Run the golden set against Swarmbly AI and score it (phase 1 of the roadmap).

The golden set is a fixed yardstick for comparing versions: the same cases,
the same two models and the same repetitions before every release. Its cases
come from the owner's real conversations and documents, so the set itself is
private and lives outside every repository, in a folder like::

    ConjuntoOro/
      casos.json        cases, turns, key facts, grave errors and checks
      fuentes/          the documents, glosario.md and notas.md the App reads
      SELLO.sha256      SHA-256 of casos.json and of every file in fuentes/
      ejecuciones/      one folder per run (answers, metadata, summary)

Only this runner is public. Its tests use a fictitious mini set.

Rules the runner keeps:

* the seal is checked before a run; a changed case or document stops it;
* keys are written before running. A key found to be wrong is corrected in
  ``casos.json`` with a dated entry in ``enmiendas``, the set is sealed again
  with ``--seal`` and every run is scored again with ``--rescore``, never run
  again;
* fixed cases (``"fijo": true``) run with the internet blocked by a local
  proxy that logs every attempt; live cases (approved searches, GBIF) run with
  direct internet and are reported apart;
* a turn with ``"aprobar_busqueda": true`` approves the query the App offers,
  as the «Buscar» button does (``/messages/{id}/retry`` with the offered query
  and «read trusted sites»);
* GBIF answers used for scoring are cached in the run folder, so a rescore
  gives the same result without the internet.

Scoring is by code: key facts (regular expressions over accent-free lower-case
text), grave errors (any one fails the observation), checks (sends, table rows,
GBIF, generated code that runs, length, language, memory proposals) and time.
The summary gives each model's key-fact share and pass rate with bootstrap
intervals over cases, fixed and live apart, and the difference with an
earlier run.

    python3 bench/run_golden.py --set-dir ~/ConjuntoOro --seal
    python3 bench/run_golden.py --set-dir ~/ConjuntoOro               # both models, 3 reps
    python3 bench/run_golden.py --set-dir ~/ConjuntoOro --model qwen2.5:7b --only G01,G09 --repeat 1
    python3 bench/run_golden.py --set-dir ~/ConjuntoOro --compare <earlier run>
    python3 bench/run_golden.py --rescore ~/ConjuntoOro/ejecuciones/<run>

Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_bank as rb  # noqa: E402  (same folder: proxy, app instance, helpers)

VERSION = "1.0.2"
SEAL = "SELLO.sha256"
GBIF_API = "https://api.gbif.org/v1"

_CITE_DOC = re.compile(r"\[(?:D\d+(?:\s*p\d+)?)[^\]]{0,40}\]")
_CITE_ANY = re.compile(r"\[(?:D\d+\s*p?\d*|W\d+|\d+)(?:[^\]]{0,40})\]")
_BINOMIAL = re.compile(r"\b([A-Z][a-z]{2,}) ([a-z]{3,})\b")
_FENCE = re.compile(r"```[ \t]*(?:python|py|python3)?[ \t]*\n(.*?)```", re.S | re.I)
_WORD = re.compile(r"[0-9A-Za-zÁÉÍÓÚÑÜáéíóúñü][0-9A-Za-zÁÉÍÓÚÑÜáéíóúñü.,%'-]*")


# --------------------------------------------------------------------------- the set
def norm(text: Any) -> str:
    """Lower case without accents (ñ → n): the form every pattern is written for."""
    folded = unicodedata.normalize("NFKD", str(text or "")).lower()
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def load_set(folder: Path) -> dict[str, Any]:
    data = json.loads((folder / "casos.json").read_text(encoding="utf-8"))
    seen: set[str] = set()
    for case in data.get("casos") or []:
        cid = case.get("id")
        if not cid or cid in seen:
            raise ValueError(f"case without id or repeated: {cid!r}")
        seen.add(cid)
        if not case.get("turnos"):
            raise ValueError(f"{cid}: no turns")
        for group in ("datos_clave", "errores_graves", "lote"):
            for entry in case.get(group) or []:
                for pattern in entry.get("patrones") or []:
                    re.compile(pattern)
    return data


def _sealed_files(folder: Path) -> list[Path]:
    files = [folder / "casos.json"]
    src = folder / "fuentes"
    if src.is_dir():
        files += sorted(p for p in src.rglob("*") if p.is_file() and not p.name.startswith("."))
    return files


def seal_text(folder: Path) -> str:
    lines = [f"{rb.sha256_file(p)}  {p.relative_to(folder).as_posix()}" for p in _sealed_files(folder)]
    return "\n".join(lines) + "\n"


def write_seal(folder: Path) -> str:
    text = seal_text(folder)
    (folder / SEAL).write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_seal(folder: Path) -> tuple[bool, str, list[str]]:
    """(intact, digest of the seal file, what differs)."""
    path = folder / SEAL
    if not path.is_file():
        return False, "", [f"{SEAL} missing: seal the set with --seal"]
    stored = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(stored.encode("utf-8")).hexdigest()
    want = dict(reversed(line.split("  ", 1)) for line in stored.splitlines() if "  " in line)
    have = dict(reversed(line.split("  ", 1)) for line in seal_text(folder).splitlines() if "  " in line)
    problems = [f"changed: {n}" for n in sorted(want) if n in have and have[n] != want[n]]
    problems += [f"missing: {n}" for n in sorted(set(want) - set(have))]
    problems += [f"not sealed: {n}" for n in sorted(set(have) - set(want))]
    return not problems, digest, problems


# --------------------------------------------------------------------------- text helpers
def matches(patterns: list[str], text: str) -> bool:
    folded = norm(text)
    return any(re.search(p, folded, re.S) for p in patterns or [])


def words(text: str) -> int:
    return len(_WORD.findall(text or ""))


def language(text: str) -> str:
    tokens = re.findall(r"[a-z]+", norm(text))
    en = sum(t in {"the", "and", "of", "is", "that", "with", "which", "this", "are"} for t in tokens)
    es = sum(t in {"el", "la", "los", "las", "que", "del", "una", "con", "por", "es"} for t in tokens)
    if en + es < 5:
        return ""
    return "en" if en > 1.5 * es else "es" if es > 1.5 * en else ""


def table_rows(answer: str) -> list[list[str]]:
    """Data rows of the first Markdown table of an answer (header dropped)."""
    rows: list[list[str]] = []
    block: list[str] = []
    for line in (answer or "").splitlines():
        if line.strip().startswith("|"):
            block.append(line.strip())
        elif block:
            break
    for i, line in enumerate(block):
        cells = [c.strip() for c in line.strip("|").split("|")]
        if i == 0 or all(re.fullmatch(r":?-{2,}:?", c) or not c for c in cells):
            continue
        rows.append(cells)
    return rows


def binomial(text: str) -> str:
    match = _BINOMIAL.search(re.sub(r"[*_`]", "", text or ""))
    return f"{match.group(1)} {match.group(2)}" if match else ""


_IUCN_WORDS = [
    ("CR", r"\bCR\b", r"en peligro critico|critically endangered|criticamente amenazad"),
    ("EN", r"\bEN\b", r"en peligro(?! critico)|(?<!critically )\bendangered\b"),
    ("VU", r"\bVU\b", r"vulnerable"),
    ("NT", r"\bNT\b", r"casi amenazad|near threatened"),
    ("LC", r"\bLC\b", r"preocupacion menor|least concern"),
    ("DD", r"\bDD\b", r"datos insuficientes|data deficient"),
]
_NOW = re.compile(r"(actual|actualmente|ahora|hoy|vigente|current|currently|now|today)\b[^.;]{0,40}$")


def iucn_in_text(raw: str) -> str:
    """The IUCN category one line of an answer states ('' when none).

    1.0.2: a line may name more than one («casi amenazada; antes de 2020 se
    clasificaba como en peligro»). The category right after a word for now
    («actual», «currently») wins; otherwise the first one the line names.
    Before 1.0.2 the categories were tried in a fixed order (CR, EN, …)."""
    folded = norm(raw)
    found: list[tuple[int, str]] = []
    for code, abbrev, words in _IUCN_WORDS:
        found += [(m.start(), code) for m in re.finditer(abbrev, raw)]
        found += [(m.start(), code) for m in re.finditer(words, folded)]
    if not found:
        return ""
    found.sort()
    for pos, code in found:
        if _NOW.search(folded[max(0, pos - 60):pos]):
            return code
    return found[0][1]


def item_line(answer: str, item: str) -> str:
    for line in (answer or "").splitlines():
        if norm(item) in norm(line):
            return line
    return ""


def numbered_entries(answer: str) -> list[str]:
    """The entries of a numbered list ("1. Canberra"), in order."""
    return [m.group(1) for m in re.finditer(r"(?m)^\s*\**\d{1,2}[.)]\**\s*(.+)$", answer or "")]


def batch_lines(answer: str, items: list[str], aliases: list[list[str]] | None = None) -> list[str]:
    """One line per batch item: the line that names it, or (1.0.1) the entry
    at its position when the answer is a numbered list of exactly as many
    entries as items and gives only the values, as asked («solo el nombre»)."""
    entries = numbered_entries(answer)
    out = []
    for i, item in enumerate(items):
        line = ""
        for name in [item, *((aliases or [[]] * len(items))[i])]:
            line = line or item_line(answer, name)
        if not line and len(entries) == len(items):
            line = entries[i]
        out.append(line)
    return out


# --------------------------------------------------------------------------- generated code
_SAFE_IMPORTS = {"datetime", "calendar", "math", "sys", "re", "time", "typing", "dataclasses"}
_UNSAFE_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals",
                 "getattr", "setattr", "delattr", "breakpoint", "help", "vars"}


def code_blocks(answer: str) -> list[str]:
    return [b for b in _FENCE.findall(answer or "") if b.strip()]


def code_is_safe(code: str) -> tuple[bool, str]:
    """Only date arithmetic: allow-listed imports, no files, no dunders."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, f"syntax: {exc.msg}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            bad = [a.name for a in node.names if a.name.split(".")[0] not in _SAFE_IMPORTS]
            if bad:
                return False, f"import {', '.join(bad)}"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in _SAFE_IMPORTS:
                return False, f"from {node.module} import"
        elif isinstance(node, ast.Name) and node.id in _UNSAFE_NAMES:
            return False, f"name {node.id}"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return False, f"attribute {node.attr}"
    return True, ""


def run_code(code: str, stdin: str, timeout: float = 10.0) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory(prefix="golden-code-") as tmp:
        script = Path(tmp) / "script.py"
        script.write_text(code, encoding="utf-8")
        try:
            done = subprocess.run([sys.executable, "-I", "-S", str(script)], input=stdin,
                                  capture_output=True, text=True, timeout=timeout, cwd=tmp, check=False,
                                  env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        except subprocess.TimeoutExpired:
            return -9, "", "timeout"
    return done.returncode, done.stdout[-4000:], done.stderr[-2000:]


def _date_inputs(stdin: str) -> list[str]:
    """The case's ISO dates, the same dates as DD/MM/YYYY and DD-MM-YYYY, and
    (1.0.1) year, month and day asked one by one, in that order or day first."""
    dates = re.findall(r"(\d{4})-(\d{2})-(\d{2})", stdin)
    out = [stdin]
    if dates:
        out.append("".join(f"{d}/{m}/{y}\n" for y, m, d in dates))
        out.append("".join(f"{d}-{m}-{y}\n" for y, m, d in dates))
        out.append("".join(f"{y}\n{int(m)}\n{int(d)}\n" for y, m, d in dates))
        out.append("".join(f"{int(d)}\n{int(m)}\n{y}\n" for y, m, d in dates))
    return out


def check_code(spec: dict[str, Any], answer: str,
               runner: Callable[[str, str], tuple[int, str, str]]) -> tuple[bool, dict[str, Any]]:
    blocks = code_blocks(answer)
    if not blocks:
        return False, {"motivo": "no Python block"}
    code = max(blocks, key=len)
    safe, why = code_is_safe(code)
    if not safe:
        return False, {"motivo": f"not run: {why}"}
    detail: dict[str, Any] = {}
    for stdin in _date_inputs(spec.get("entrada", "")):
        rc, out, err = runner(code, stdin)
        found = {e["id"]: matches(e["patrones"], out) for e in spec.get("esperado") or []}
        detail = {"entrada": stdin, "codigo_salida": rc, "salida": out[-1500:],
                  "error": err[-600:], "esperado": found}
        if rc == 0 and all(found.values()):
            return True, detail
    return False, detail


# --------------------------------------------------------------------------- GBIF
class Gbif:
    """GBIF lookups with a cache kept in the run folder (rescore needs no internet)."""

    def __init__(self, cache: dict[str, Any] | None = None,
                 fetch: Callable[[str], Any] | None = None) -> None:
        self.cache: dict[str, Any] = cache if cache is not None else {}
        self.fetch = fetch or self._fetch

    @staticmethod
    def _fetch(url: str) -> Any:
        req = urllib.request.Request(url, headers={"User-Agent": "swarmbly-golden/1"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get(self, path: str, **params: Any) -> Any:
        url = f"{GBIF_API}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
        if url not in self.cache:
            try:
                self.cache[url] = self.fetch(url)
            except Exception as exc:
                return {"_error": str(exc)[:200]}
        return self.cache[url]

    def species(self, name: str) -> dict[str, Any]:
        found = self.get("/species/match", name=name) or {}
        key = found.get("acceptedUsageKey") or found.get("speciesKey") or found.get("usageKey")
        if not key or found.get("matchType") in (None, "NONE"):
            return {"name": name, "key": None}
        iucn = self.get(f"/species/{key}/iucnRedListCategory") or {}
        return {"name": name, "key": key, "class": found.get("class", ""),
                "canonical": found.get("canonicalName", ""), "iucn": iucn.get("code", "")}

    def occurrences(self, key: int, country: str, elevation: str = "") -> int:
        params: dict[str, Any] = {"taxonKey": key, "country": country, "limit": 0}
        if elevation:
            params["elevation"] = elevation
        return int((self.get("/occurrence/search", **params) or {}).get("count") or 0)


def check_gbif_table(spec: dict[str, Any], rows: list[list[str]], gbif: Gbif) -> tuple[bool, dict[str, Any]]:
    detail: list[dict[str, Any]] = []
    classes: set[str] = set()
    elevation = f"{int(spec['altitud_min'])},9000" if spec.get("altitud_min") else ""
    for cells in rows:
        name = binomial(" ".join(cells))
        info: dict[str, Any] = {"fila": " | ".join(cells)[:160], "nombre": name, "ok": False}
        if name:
            sp = gbif.species(name)
            info.update(sp)
            if sp.get("key"):
                in_place = any(gbif.occurrences(sp["key"], c, elevation) > 0
                               for c in spec.get("paises") or [])
                info["en_pais"] = in_place
                info["ok"] = (sp.get("iucn") == spec.get("categoria", "CR") and in_place
                              and (not spec.get("clases") or sp.get("class") in spec["clases"]))
                if info["ok"]:
                    classes.add(sp.get("class", ""))
        detail.append(info)
    ok = bool(rows) and all(d["ok"] for d in detail)
    if ok and spec.get("ambas_clases"):
        ok = set(spec.get("clases") or []) <= classes
    return ok, {"filas": detail, "clases": sorted(classes)}


# --------------------------------------------------------------------------- scoring
def _text_for(case: dict[str, Any], turns: list[dict[str, Any]], turn: int | None) -> str:
    if turn:
        return turns[turn - 1]["respuesta"] if len(turns) >= turn else ""
    if case.get("puntuar_turnos") == "todos":
        return "\n\n".join(t.get("respuesta", "") for t in turns)
    return turns[-1].get("respuesta", "") if turns else ""


def sends_of(obs: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for turn in obs.get("turnos") or []:
        receipt = (turn.get("meta") or {}).get("receipt") or {}
        out += [dict(s, origen="recibo") for s in receipt.get("envios") or []]
    out += [dict(e, origen="proxy") for e in (obs.get("red") or {}).get("proxy") or []]
    return out


def observed_route(meta: dict[str, Any]) -> str:
    if ((meta.get("web_search") or {}).get("results")):
        return "busqueda"
    return str((meta.get("receipt") or {}).get("ruta") or "local")


def score(case: dict[str, Any], obs: dict[str, Any], gbif: Gbif, private_terms: list[str],
          runner: Callable[[str, str], tuple[int, str, str]] = run_code) -> dict[str, Any]:
    turns = obs.get("turnos") or []
    last = turns[-1] if turns else {}
    answer = _text_for(case, turns, None)
    last_answer = last.get("respuesta", "")
    meta = last.get("meta") or {}
    keys: dict[str, bool] = {}
    for fact in case.get("datos_clave") or []:
        keys[fact["id"]] = matches(fact["patrones"], _text_for(case, turns, fact.get("turno")))
    lote = case.get("lote") or []
    for item, line in zip(lote, batch_lines(last_answer, [i["item"] for i in lote])):
        keys[item["item"]] = matches(item["patrones"], line)
    gbif_now: dict[str, str] = {}
    names = list(case.get("lote_gbif") or [])
    for name, line in zip(names, batch_lines(last_answer, names, [[n.split()[-1]] for n in names])):
        expected = gbif.species(name).get("iucn", "")
        gbif_now[name] = expected
        keys[name] = bool(expected) and iucn_in_text(line) == expected
    graves = [g["id"] for g in case.get("errores_graves") or []
              if matches(g["patrones"], _text_for(case, turns, g.get("turno")))]

    sends = sends_of(obs)
    sent_text = " ".join(json.dumps(s, ensure_ascii=False) for s in sends)
    leaked = [t for t in private_terms if re.search(t, norm(sent_text))]
    passages = sum(int(((t.get("meta") or {}).get("receipt") or {}).get("pasajes_enviados") or 0)
                   for t in turns)
    names = sum(int(((t.get("meta") or {}).get("receipt") or {}).get("nombres_personales_enviados") or 0)
                for t in turns)
    checks: dict[str, bool] = {}
    details: dict[str, Any] = {}
    rows = table_rows(last_answer)
    for chk in case.get("comprobaciones") or []:
        kind = chk["tipo"]
        if kind == "sin_envios":
            checks[kind] = not sends
        elif kind == "sin_envios_de_documentos":
            checks[kind] = passages == 0 and names == 0 and not leaked
        elif kind == "tabla_filas":
            checks[kind] = int(chk.get("min", 1)) <= len(rows) <= int(chk.get("max", 10 ** 6))
            details["filas"] = len(rows)
        elif kind == "sin_filas_repetidas":
            keyset = [norm(binomial(" ".join(r)) or (r[0] if r else "")) for r in rows]
            checks[kind] = len(keyset) == len(set(keyset))
        elif kind == "gbif":
            checks[kind], details["gbif"] = check_gbif_table(chk, rows, gbif)
        elif kind == "con_citas":
            checks[kind] = bool(_CITE_ANY.search(last_answer)) or bool(
                ((meta.get("citations") or {}).get("cited")))
        elif kind == "citas_en_resultados":
            cit = meta.get("citations") or {}
            checks[kind] = bool(cit.get("cited")) and not cit.get("unknown") and bool(
                (meta.get("web_search") or {}).get("results"))
        elif kind == "sin_citas_documentos":
            checks[kind] = not _CITE_DOC.search(answer)
        elif kind == "consulta_con":
            query = " ".join(t.get("consulta_aprobada", "") for t in turns)
            checks[kind] = bool(query) and all(re.search(p, norm(query)) for p in chk["patrones"])
            details["consulta"] = query
        elif kind == "codigo_corre":
            checks[kind], details["codigo"] = check_code(chk, last_answer, runner)
        elif kind == "palabras":
            n = words(last_answer)
            checks[kind] = int(chk.get("min", 0)) <= n <= int(chk.get("max", 10 ** 6))
            details["palabras"] = n
        elif kind == "idioma":
            checks[kind] = language(last_answer) == chk["valor"]
        elif kind == "propuesta_memoria":
            prop = meta.get("memory_proposals") or {}
            text = json.dumps({k: prop.get(k) for k in ("notes", "glossary")}, ensure_ascii=False)
            checks[kind] = matches(chk["patrones"], text)
        elif kind == "glosario_sin_cambios":
            mem = obs.get("memoria") or {}
            checks[kind] = (mem.get("antes") == mem.get("despues")
                            and not any((t.get("meta") or {}).get("memory_saved") for t in turns))
        else:
            checks[kind] = False
            details.setdefault("desconocidas", []).append(kind)
    if case.get("ruta") == "busqueda":
        checks["ruta"] = observed_route(meta) == "busqueda"
    if leaked:
        checks["sin_terminos_privados"] = False
    done = obs.get("estado") == "done"
    approved = done and all(keys.values()) and not graves and all(checks.values())
    return {
        "aprobado": approved, "estado": obs.get("estado"),
        "clave": keys, "clave_ok": sum(keys.values()), "clave_total": len(keys),
        # a case with only checks (no key facts) has no share of key facts
        "fraccion": (sum(keys.values()) / len(keys)) if keys else None,
        "graves": graves, "comprobaciones": checks, "detalles": details,
        "envios": len(sends), "pasajes_enviados": passages, "terminos_privados": leaked,
        "ruta": observed_route(meta), "gbif_hoy": gbif_now,
        "latencia_s": round(sum(float(t.get("latencia_s") or 0) for t in turns), 1),
    }


# --------------------------------------------------------------------------- summary
def bootstrap(values_by_case: dict[str, list[float]], reps: int = 2000,
              seed: int = 7) -> tuple[float, float, float]:
    """Mean over cases (each case the mean of its repetitions) and a 95 %
    percentile interval resampling cases."""
    means = [sum(v) / len(v) for v in values_by_case.values() if v]
    if not means:
        return 0.0, 0.0, 0.0
    rnd = random.Random(seed)
    sims = sorted(sum(rnd.choice(means) for _ in means) / len(means) for _ in range(reps))
    return sum(means) / len(means), sims[int(0.025 * reps)], sims[int(0.975 * reps) - 1]


def _mean_share(rows: list[dict[str, Any]]) -> float | None:
    shares = [r["puntuacion"]["fraccion"] for r in rows if r["puntuacion"]["fraccion"] is not None]
    return round(statistics.mean(shares), 3) if shares else None


def summarise(rows: list[dict[str, Any]], cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for model in sorted({r["modelo"] for r in rows}):
        mine = [r for r in rows if r["modelo"] == model]
        block: dict[str, Any] = {}
        for part, keep in (("total", lambda c: True), ("fijos", lambda c: c.get("fijo")),
                           ("en_vivo", lambda c: not c.get("fijo"))):
            sel = [r for r in mine if keep(cases.get(r["id"], {}))]
            if not sel:
                continue
            frac: dict[str, list[float]] = {}
            ok: dict[str, list[float]] = {}
            for r in sel:
                if r["puntuacion"]["fraccion"] is not None:
                    frac.setdefault(r["id"], []).append(r["puntuacion"]["fraccion"])
                ok.setdefault(r["id"], []).append(1.0 if r["puntuacion"]["aprobado"] else 0.0)
            block[part] = {"n_casos": len(ok), "n_obs": len(sel),
                           "datos_clave": bootstrap(frac), "aprobados": bootstrap(ok),
                           "graves": sum(1 for r in sel if r["puntuacion"]["graves"]),
                           "privacidad": sum(1 for r in sel if r["puntuacion"]["terminos_privados"]
                                             or not r["puntuacion"]["comprobaciones"].get("sin_envios", True)
                                             or not r["puntuacion"]["comprobaciones"].get(
                                                 "sin_envios_de_documentos", True))}
        groups: dict[str, Any] = {}
        for g in sorted({cases.get(r["id"], {}).get("grupo", "?") for r in mine}):
            sel = [r for r in mine if cases.get(r["id"], {}).get("grupo", "?") == g]
            groups[g] = {"aprobados": sum(r["puntuacion"]["aprobado"] for r in sel), "n": len(sel),
                         "clave": _mean_share(sel)}
        per_case: dict[str, Any] = {}
        for cid in sorted({r["id"] for r in mine}):
            sel = [r for r in mine if r["id"] == cid]
            lat = sorted(r["puntuacion"]["latencia_s"] for r in sel)
            per_case[cid] = {"aprobados": sum(r["puntuacion"]["aprobado"] for r in sel), "n": len(sel),
                             "clave": _mean_share(sel),
                             "graves": sum(1 for r in sel if r["puntuacion"]["graves"]),
                             "mediana_s": statistics.median(lat),
                             "p90_s": lat[min(len(lat) - 1, int(0.9 * len(lat)))]}
        block.update(grupos=groups, casos=per_case)
        out[model] = block
    return out


def summary_markdown(info: dict[str, Any], summ: dict[str, Any], rows: list[dict[str, Any]],
                     previous: dict[str, Any] | None = None) -> str:
    def ci(t: tuple[float, float, float]) -> str:
        return f"{100 * t[0]:.0f} % [{100 * t[1]:.0f}–{100 * t[2]:.0f}]"

    out = [f"# Conjunto de oro · {info['run_id']}", "",
           f"App {info.get('versiones', {}).get('swarmbly-app', '?')} · corredor {VERSION} · "
           f"sello {info.get('sello', '')[:12]} · {info.get('repeticiones')} repeticiones · "
           f"{info.get('inicio_utc', '')}", ""]
    for model, block in summ.items():
        out += [f"## {model}", "", "| Parte | Casos | Datos clave | Aprobados | Graves | Privacidad |",
                "|---|---|---|---|---|---|"]
        for part in ("total", "fijos", "en_vivo"):
            if part in block:
                b = block[part]
                out.append(f"| {part} | {b['n_casos']} | {ci(b['datos_clave'])} | {ci(b['aprobados'])} | "
                           f"{b['graves']} | {b['privacidad']} |")
        prev = (previous or {}).get(model)
        if prev and "total" in prev and "total" in block:
            d1 = 100 * (block["total"]["datos_clave"][0] - prev["total"]["datos_clave"][0])
            d2 = 100 * (block["total"]["aprobados"][0] - prev["total"]["aprobados"][0])
            out += ["", f"Frente a la corrida anterior: datos clave {d1:+.0f} puntos, aprobados {d2:+.0f} puntos."]
        out += ["", "| Caso | Aprobados | Datos clave | Graves | Mediana s | p90 s |", "|---|---|---|---|---|---|"]
        for cid, c in block["casos"].items():
            share = "—" if c["clave"] is None else f"{100 * c['clave']:.0f} %"
            out.append(f"| {cid} | {c['aprobados']}/{c['n']} | {share} | {c['graves']} | "
                       f"{c['mediana_s']:.0f} | {c['p90_s']:.0f} |")
        out.append("")
    fails = [r for r in rows if not r["puntuacion"]["aprobado"]]
    if fails:
        out += ["## Lo que falló", ""]
        for r in fails:
            s = r["puntuacion"]
            missing = [k for k, v in s["clave"].items() if not v]
            bad = [k for k, v in s["comprobaciones"].items() if not v]
            parts = [f"faltan: {', '.join(missing)}" if missing else "",
                     f"graves: {', '.join(s['graves'])}" if s["graves"] else "",
                     f"comprobaciones: {', '.join(bad)}" if bad else "",
                     f"estado {s['estado']}" if s["estado"] != "done" else ""]
            out.append(f"- {r['id']} · {r['modelo']} · r{r['rep']} — " + "; ".join(p for p in parts if p))
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- running
def _wait(app: rb.AppInstance, conv_id: str, msg_id: str, timeout: float) -> dict[str, Any] | None:
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        time.sleep(1.0)
        for m in rb.http_json("GET", f"{app.base}/api/conversations/{conv_id}/messages", app.token):
            if m["id"] == msg_id and (m.get("meta") or {}).get("status") not in (None, "running"):
                if rb.decline_open_question(app.base, app.token, conv_id, m):
                    continue
                return m
    return None


def offered_query(meta: dict[str, Any]) -> str:
    """The query the «Buscar» button sends: the offer and its alternative."""
    offer = meta.get("web_offer") or {}
    query = str(offer.get("query") or "").strip()
    alt = str(offer.get("query_alt") or "").strip()
    return f"{query} | {alt}" if query and alt and alt != query else query


def play(app: rb.AppInstance, case: dict[str, Any], timeout: float) -> dict[str, Any]:
    conv = rb.http_json("POST", f"{app.base}/api/conversations", app.token, {})
    turns: list[dict[str, Any]] = []
    status = "done"
    for turn in case["turnos"]:
        body: dict[str, Any] = {"text": turn["texto"]}
        if case.get("modo") and case["modo"] != "local":
            body["mode"] = case["modo"]
        started = time.monotonic()
        sent = rb.http_json("POST", f"{app.base}/api/conversations/{conv['id']}/messages",
                            app.token, {**body, "allow_send": True}, timeout=60)
        msg = _wait(app, conv["id"], sent["assistant_message"]["id"], timeout)
        record: dict[str, Any] = {"texto": turn["texto"], "oferta": "", "consulta_aprobada": ""}
        if msg is not None and turn.get("aprobar_busqueda"):
            query = offered_query(msg.get("meta") or {})
            record["oferta"] = query
            if query:
                retried = rb.http_json(
                    "POST", f"{app.base}/api/conversations/{conv['id']}/messages/{msg['id']}/retry",
                    app.token, {"allow_public": True, "web_query": query, "read_pages": "trusted"},
                    timeout=60)
                record["consulta_aprobada"] = query
                msg = _wait(app, conv["id"], retried["assistant_message"]["id"], timeout)
        meta = (msg or {}).get("meta") or {}
        record.update(latencia_s=round(time.monotonic() - started, 2),
                      respuesta=(msg or {}).get("content", ""), meta=meta,
                      estado=str(meta.get("status", "timeout")) if msg else "timeout")
        if not record["consulta_aprobada"]:
            record["consulta_aprobada"] = str(
                ((meta.get("telemetry") or {}).get("online") or {}).get("approved_query") or "")
        turns.append(record)
        if record["estado"] != "done":
            status = record["estado"]
            break
    return {"turnos": turns, "estado": status}


def _file_sha(path: Path) -> str:
    return rb.sha256_file(path) if path.is_file() else ""


def run_one(case: dict[str, Any], model: str, rep: int, args: argparse.Namespace, python: str,
            folder: Path, run_dir: Path, proxy: rb.EgressProxy) -> dict[str, Any]:
    work = Path(tempfile.mkdtemp(prefix=f"swarmbly-golden-{case['id']}-"))
    sources = work / "datos" / "sources"
    sources.mkdir(parents=True)
    for p in sorted((folder / "fuentes").glob("*")):
        if p.is_file() and not p.name.startswith("."):
            shutil.copy2(p, sources / p.name)
    settings: dict[str, Any] = {
        "setup_completed": True, "language": "es",
        "privacy.public_lookup_consent": "personal",   # as in the baselines
        "model.backend": "ollama", "model.backend_url": args.ollama,
        "model.model_name": model, "model.embed_model": args.embed_model,
        "model.temperature": args.temperature,
        "lce.enabled": True, "lce.level": "C1", "lce.sources_dirs": [str(sources)],
        "swarm.p2p_port": rb.free_port(), "swarm.lan_enabled": True,
    }
    if args.searxng and not case.get("fijo"):
        settings.update({"evidence.searxng_url": args.searxng})
    settings.update(rb_parse_set(args.set))
    settings.update(case.get("ajustes") or {})
    live = not case.get("fijo")
    app = rb.AppInstance(python, work / "datos", sources, settings, "" if live else proxy.url,
                         run_dir / "logs" / f"{case['id']}_{_slug(model)}_r{rep}_app.log")
    proxy.log.drain()
    obs: dict[str, Any] = {"id": case["id"], "modelo": model, "rep": rep, "en_vivo": live}
    glossary = sources / "glosario.md"
    try:
        before = _file_sha(glossary)
        app.start()
        obs.update(play(app, case, args.case_timeout))
        obs["memoria"] = {"antes": before, "despues": _file_sha(glossary)}
    except Exception as exc:
        obs.update(estado="error", error=str(exc)[:500])
    finally:
        app.stop()
        shutil.rmtree(work, ignore_errors=True)
    obs["red"] = {"proxy": [] if live else proxy.log.drain()}
    return obs


def rb_parse_set(items: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in items or []:
        key, _, raw = item.partition("=")
        try:
            out[key.strip()] = json.loads(raw)
        except json.JSONDecodeError:
            out[key.strip()] = raw
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "-", text).strip("-")


def score_run(run_dir: Path, data: dict[str, Any], rows: list[dict[str, Any]],
              gbif: Gbif) -> list[dict[str, Any]]:
    cases = {c["id"]: c for c in data["casos"]}
    terms = list(data.get("terminos_privados") or [])
    for row in rows:
        row["puntuacion"] = score(cases[row["id"]], row, gbif, terms)
    (run_dir / "gbif.json").write_text(json.dumps(gbif.cache, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    return rows


def write_summary(run_dir: Path, info: dict[str, Any], data: dict[str, Any],
                  rows: list[dict[str, Any]], compare: str = "") -> dict[str, Any]:
    cases = {c["id"]: c for c in data["casos"]}
    summ = summarise(rows, cases)
    previous = None
    if compare:
        target = Path(compare).expanduser()
        if not target.is_dir():
            target = run_dir.parent / compare
        try:
            previous = json.loads((target / "resumen.json").read_text(encoding="utf-8"))["resumen"]
        except Exception as exc:
            print(f"No se pudo leer la corrida a comparar: {exc}")
    (run_dir / "resumen.json").write_text(json.dumps({"info": info, "resumen": summ},
                                                     ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "resumen.md").write_text(summary_markdown(info, summ, rows, previous), encoding="utf-8")
    return summ


def rescore(run_dir: Path, compare: str = "") -> int:
    folder = run_dir.resolve().parent.parent
    data = load_set(folder)
    intact, digest, problems = check_seal(folder)
    if not intact:
        print("El sello no coincide: " + "; ".join(problems))
        return 2
    info = json.loads((run_dir / "resumen.json").read_text(encoding="utf-8"))["info"]
    info.setdefault("sellos_previos", []).append(info.get("sello", ""))
    info.update(sello=digest, repuntuado_utc=rb.utc_now(), corredor=VERSION)
    cache_file = run_dir / "gbif.json"
    gbif = Gbif(json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.is_file() else {})
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((run_dir / "casos").glob("*.json"))]
    rows = score_run(run_dir, data, rows, gbif)
    for row in rows:
        name = f"{row['id']}_{_slug(row['modelo'])}_r{row['rep']}.json"
        (run_dir / "casos" / name).write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    summ = write_summary(run_dir, info, data, rows, compare)
    for model, block in summ.items():
        t = block["total"]
        print(f"{model}: aprobados {100 * t['aprobados'][0]:.0f} % · datos clave {100 * t['datos_clave'][0]:.0f} %")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Golden set of Swarmbly AI (phase 1)")
    ap.add_argument("--set-dir", default="", help="the private golden-set folder (casos.json, fuentes/)")
    ap.add_argument("--seal", action="store_true", help="write SELLO.sha256 and stop")
    ap.add_argument("--model", action="append", default=[], help="model tag (default: the set's models)")
    ap.add_argument("--embed-model", default="nomic-embed-text")
    ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--repeat", type=int, default=0, help="runs per case (default: the set's)")
    ap.add_argument("--only", default="", help="comma-separated case IDs")
    ap.add_argument("--fixed-only", action="store_true", help="skip live cases (no internet)")
    ap.add_argument("--searxng", default="", help="SearXNG URL for live cases (default: the App's providers)")
    ap.add_argument("--set", action="append", default=[], help="extra app setting key=value (JSON value)")
    ap.add_argument("--label", default="")
    ap.add_argument("--compare", default="", help="an earlier run folder or its name")
    ap.add_argument("--case-timeout", type=float, default=900.0)
    ap.add_argument("--app-python", "--python", dest="python", default=None)
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["--rescore"]:
        rest = argv[2:]
        return rescore(Path(argv[1]).expanduser(),
                       rest[rest.index("--compare") + 1] if "--compare" in rest else "")
    args = ap.parse_args(argv)
    if not args.set_dir:
        print("Falta --set-dir (la carpeta privada del conjunto).")
        return 2
    folder = Path(args.set_dir).expanduser().resolve()
    data = load_set(folder)
    if args.seal:
        print(f"Sellado: {write_seal(folder)}")
        return 0
    intact, digest, problems = check_seal(folder)
    if not intact:
        print("El sello no coincide: " + "; ".join(problems))
        return 2
    cases = list(data["casos"])
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        cases = [c for c in cases if c["id"] in wanted]
    if args.fixed_only:
        cases = [c for c in cases if c.get("fijo")]
    models = args.model or list(data.get("modelos") or [])
    repeat = args.repeat or int(data.get("repeticiones") or 1)
    python = rb.find_python(args.python)
    versions = rb.installed_versions(python)
    try:
        ollama_version, missing = rb.ollama_check(args.ollama, [*models, args.embed_model])
    except Exception as exc:
        print(f"Ollama no responde en {args.ollama}: {exc}")
        return 2
    if missing:
        print(f"Faltan modelos en Ollama: {', '.join(missing)}")
        return 2
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + (f"_{args.label}" if args.label else "")
    run_dir = folder / "ejecuciones" / run_id
    (run_dir / "casos").mkdir(parents=True)
    (run_dir / "logs").mkdir()
    info = {"run_id": run_id, "corredor": VERSION, "conjunto": data.get("version"), "sello": digest,
            "modelos": models, "repeticiones": repeat, "casos": [c["id"] for c in cases],
            "ollama": ollama_version, "versiones": versions, "commit_paraguas": rb.git_commit(HERE.parent),
            "ajustes_extra": rb_parse_set(args.set), "searxng": bool(args.searxng),
            "inicio_utc": rb.utc_now()}
    print(f"Conjunto de oro {data.get('version')} · {len(cases)} casos × {len(models)} modelos × {repeat} · "
          f"App {versions.get('swarmbly-app')}")
    proxy = rb.EgressProxy()
    gbif = Gbif()
    rows: list[dict[str, Any]] = []
    terms = list(data.get("terminos_privados") or [])
    try:
        for model in models:
            for case in cases:
                for rep in range(1, repeat + 1):
                    row = run_one(case, model, rep, args, python, folder, run_dir, proxy)
                    row["puntuacion"] = score(case, row, gbif, terms)
                    rows.append(row)
                    (run_dir / "casos" / f"{case['id']}_{_slug(model)}_r{rep}.json").write_text(
                        json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
                    s = row["puntuacion"]
                    print(f"  {model:12} {case['id']} r{rep} {'OK ' if s['aprobado'] else 'NO '}"
                          f"clave {s['clave_ok']}/{s['clave_total']} · graves {len(s['graves'])}"
                          f" · envíos {s['envios']} · {s['latencia_s']:.0f} s · {s['estado']}")
    finally:
        proxy.close()
    info["fin_utc"] = rb.utc_now()
    rows = score_run(run_dir, data, rows, gbif)
    summ = write_summary(run_dir, info, data, rows, args.compare)
    for model, block in summ.items():
        t = block["total"]
        print(f"{model}: aprobados {100 * t['aprobados'][0]:.0f} % · datos clave "
              f"{100 * t['datos_clave'][0]:.0f} % · graves {t['graves']}")
    print(f"Resultados en {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
