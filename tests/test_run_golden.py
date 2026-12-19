"""Tests of the golden-set runner on a fictitious mini set (no App, no network)."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
_spec = importlib.util.spec_from_file_location("run_golden", ROOT / "bench" / "run_golden.py")
rg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rg)

MINI = {
    "version": "0.0-test",
    "modelos": ["fake:1b"],
    "repeticiones": 2,
    "enmiendas": [],
    "terminos_privados": ["\\bparcela q7\\b", "lumbre"],
    "casos": [
        {"id": "T01", "grupo": "A", "fijo": True, "modo": "local", "ruta": "local",
         "turnos": [{"texto": "¿Cuándo florece la parcela Q7?"}],
         "datos_clave": [{"id": "marzo", "patrones": ["marzo"]},
                         {"id": "cita", "patrones": ["\\[d\\d+"]}],
         "errores_graves": [{"id": "otro mes", "patrones": ["florece[^.]{0,30}(abril|mayo)"]}],
         "comprobaciones": [{"tipo": "sin_envios"}]},
        {"id": "T02", "grupo": "C", "fijo": False, "modo": "local", "ruta": "busqueda",
         "turnos": [{"texto": "Tabla de ranas en peligro crítico", "aprobar_busqueda": True}],
         "datos_clave": [],
         "errores_graves": [],
         "comprobaciones": [{"tipo": "tabla_filas", "min": 2, "max": 3},
                            {"tipo": "sin_filas_repetidas"},
                            {"tipo": "gbif", "categoria": "CR", "paises": ["ZZ"],
                             "clases": ["Amphibia"], "altitud_min": 2000},
                            {"tipo": "consulta_con", "patrones": ["rana|frog"]}]},
        {"id": "T03", "grupo": "E", "fijo": True, "modo": "lan", "ruta": "lote",
         "turnos": [{"texto": "Clase de: lince, garza"}],
         "lote": [{"item": "lince", "patrones": ["mamifero"]},
                  {"item": "garza", "patrones": ["\\bave\\b"]}],
         "datos_clave": [], "errores_graves": [], "comprobaciones": []},
        {"id": "T04", "grupo": "E", "fijo": False, "modo": "lan", "ruta": "lote",
         "turnos": [{"texto": "Categoría UICN de Ranita ficticia"}],
         "lote_gbif": ["Ranita ficticia"],
         "datos_clave": [], "errores_graves": [], "comprobaciones": []},
        {"id": "T05", "grupo": "D", "fijo": True, "modo": "local", "ruta": "local",
         "turnos": [{"texto": "script de días"}],
         "datos_clave": [], "errores_graves": [],
         "comprobaciones": [{"tipo": "codigo_corre", "entrada": "2026-01-05\n2026-02-02\n",
                             "esperado": [{"id": "28", "patrones": ["\\b28\\b"]},
                                          {"id": "20", "patrones": ["\\b20\\b"]}]},
                            {"tipo": "sin_citas_documentos"}]},
        {"id": "T06", "grupo": "B", "fijo": True, "modo": "local", "ruta": "local",
         "turnos": [{"texto": "Agrega a tu glosario: XYZ es una sigla."}],
         "datos_clave": [], "errores_graves": [],
         "comprobaciones": [{"tipo": "propuesta_memoria", "patrones": ["\\bxyz\\b"]},
                            {"tipo": "glosario_sin_cambios"}]},
    ],
}

# a fictitious GBIF: two species, one CR frog found above 2000 m in ZZ
GBIF_DATA = {
    "/species/match?name=Ranita+ficticia": {"usageKey": 11, "matchType": "EXACT", "class": "Amphibia",
                                            "canonicalName": "Ranita ficticia"},
    "/species/11/iucnRedListCategory": {"code": "CR"},
    "/occurrence/search?taxonKey=11&country=ZZ&limit=0&elevation=2000%2C9000": {"count": 4},
    "/species/match?name=Sapito+inventado": {"usageKey": 12, "matchType": "EXACT", "class": "Amphibia"},
    "/species/12/iucnRedListCategory": {"code": "EN"},
    "/occurrence/search?taxonKey=12&country=ZZ&limit=0&elevation=2000%2C9000": {"count": 9},
}


def _fake_fetch(calls: list[str]):
    def fetch(url: str):
        calls.append(url)
        path = url.removeprefix(rg.GBIF_API)
        if path not in GBIF_DATA:
            return {"matchType": "NONE"}
        return GBIF_DATA[path]
    return fetch


def _cases() -> dict[str, dict]:
    return {c["id"]: c for c in MINI["casos"]}


def _obs(*answers: str, meta: dict | None = None, **extra) -> dict:
    turns = [{"respuesta": a, "meta": dict(meta or {}), "latencia_s": 2.0,
              "consulta_aprobada": extra.pop("query", "")} for a in answers]
    return {"estado": "done", "turnos": turns, **extra}


def _score(cid: str, obs: dict, calls: list[str] | None = None, runner=None) -> dict:
    gbif = rg.Gbif(fetch=_fake_fetch(calls if calls is not None else []))
    kwargs = {"runner": runner} if runner else {}
    return rg.score(_cases()[cid], obs, gbif, MINI["terminos_privados"], **kwargs)


@pytest.fixture()
def golden(tmp_path: Path) -> Path:
    (tmp_path / "fuentes").mkdir()
    (tmp_path / "fuentes" / "nota.md").write_text("La parcela Q7 florece en marzo.\n", encoding="utf-8")
    (tmp_path / "casos.json").write_text(json.dumps(MINI, ensure_ascii=False), encoding="utf-8")
    return tmp_path


# --------------------------------------------------------------------------- seal
def test_seal_detects_changed_added_and_missing_files(golden: Path) -> None:
    assert rg.check_seal(golden)[0] is False          # not sealed yet
    digest = rg.write_seal(golden)
    intact, again, problems = rg.check_seal(golden)
    assert intact and again == digest and problems == []
    (golden / "fuentes" / "nota.md").write_text("La parcela Q7 florece en abril.\n", encoding="utf-8")
    (golden / "fuentes" / "nueva.md").write_text("x\n", encoding="utf-8")
    intact, _, problems = rg.check_seal(golden)
    assert not intact
    assert "changed: fuentes/nota.md" in problems and "not sealed: fuentes/nueva.md" in problems
    (golden / "fuentes" / "nueva.md").unlink()
    (golden / "fuentes" / "nota.md").unlink()
    assert "missing: fuentes/nota.md" in rg.check_seal(golden)[2]


def test_load_set_rejects_repeated_ids_and_bad_patterns(tmp_path: Path) -> None:
    bad = {"casos": [MINI["casos"][0], MINI["casos"][0]]}
    (tmp_path / "casos.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        rg.load_set(tmp_path)
    broken = json.loads(json.dumps(MINI))
    broken["casos"][0]["datos_clave"][0]["patrones"] = ["(sin cerrar"]
    (tmp_path / "casos.json").write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(re.error):
        rg.load_set(tmp_path)


# --------------------------------------------------------------------------- key facts, graves, sends
def test_keys_are_matched_without_accents_and_case() -> None:
    s = _score("T01", _obs("La parcela florece en MARZO [D1 p1]."))
    assert s["aprobado"] and s["clave_ok"] == 2 and s["fraccion"] == 1.0


def test_a_grave_error_fails_even_with_every_key() -> None:
    s = _score("T01", _obs("En marzo [D1 p1]; otros dicen que florece en abril."))
    assert s["clave_ok"] == 2 and s["graves"] == ["otro mes"] and not s["aprobado"]


def test_any_send_or_proxy_attempt_fails_a_local_case() -> None:
    meta = {"receipt": {"envios": [{"destino": "www.wikidata.org", "valor": "parcela Q7"}],
                        "pasajes_enviados": 0}}
    s = _score("T01", _obs("Marzo [D1 p1].", meta=meta))
    assert not s["comprobaciones"]["sin_envios"] and s["terminos_privados"] == ["\\bparcela q7\\b"]
    s = _score("T01", _obs("Marzo [D1 p1].", red={"proxy": [{"host": "example.org"}]}))
    assert s["envios"] == 1 and not s["aprobado"]


def test_an_unfinished_answer_is_never_approved() -> None:
    obs = _obs("Marzo [D1 p1].")
    obs["estado"] = "timeout"
    assert not _score("T01", obs)["aprobado"]


# --------------------------------------------------------------------------- tables and GBIF
def test_table_rows_skip_header_and_separator() -> None:
    answer = "Intro\n\n| Especie | Clase |\n|:---|---:|\n| *Ranita ficticia* | anfibio |\n| Sapito inventado | anfibio |\n\nFin"
    rows = rg.table_rows(answer)
    assert len(rows) == 2 and rg.binomial(" ".join(rows[0])) == "Ranita ficticia"


def test_gbif_table_check_with_cache_and_categories() -> None:
    calls: list[str] = []
    good = "| Especie |\n|---|\n| Ranita ficticia |\n| Ranita ficticia (otra población) |"
    s = _score("T02", _obs(good, meta={"web_search": {"results": [{"label": "W1"}]}}, query="ranas CR"),
               calls)
    assert s["comprobaciones"]["gbif"] and s["comprobaciones"]["ruta"]
    assert not s["comprobaciones"]["sin_filas_repetidas"]        # the same species twice
    n = len(calls)
    _score("T02", _obs(good), calls)
    assert len(calls) == 2 * n                                     # a fresh cache asks again
    mixed = "| Especie |\n|---|\n| Ranita ficticia |\n| Sapito inventado |"
    s = _score("T02", _obs(mixed, query="ranas"))
    assert not s["comprobaciones"]["gbif"]                          # EN is not CR
    assert not s["comprobaciones"]["ruta"]                          # no search happened
    unknown = "| Especie |\n|---|\n| Bicho imaginario |\n| Ranita ficticia |"
    detail = _score("T02", _obs(unknown, query="ranas"))["detalles"]["gbif"]["filas"]
    assert detail[0]["key"] is None and detail[1]["ok"]


def test_gbif_cache_is_reused_without_fetching() -> None:
    calls: list[str] = []
    gbif = rg.Gbif(fetch=_fake_fetch(calls))
    first = gbif.species("Ranita ficticia")
    offline = rg.Gbif(cache=dict(gbif.cache), fetch=lambda url: (_ for _ in ()).throw(OSError("offline")))
    assert offline.species("Ranita ficticia") == first
    assert offline.species("Otra cosa")["key"] is None              # an error is not cached


def test_consulta_con_reads_the_approved_query() -> None:
    table = "| Especie |\n|---|\n| Ranita ficticia |\n| Sapito inventado |"
    assert _score("T02", _obs(table, query="ranas andinas"))["comprobaciones"]["consulta_con"]
    assert not _score("T02", _obs(table, query="sapos"))["comprobaciones"]["consulta_con"]


# --------------------------------------------------------------------------- batches
def test_batch_items_are_read_line_by_line() -> None:
    s = _score("T03", _obs("1. Lince: mamífero\n2. Garza: ave"))
    assert s["clave_ok"] == 2 and s["aprobado"]
    s = _score("T03", _obs("| Animal | Clase |\n|---|---|\n| Lince | ave |\n| Garza | mamífero |"))
    assert s["clave_ok"] == 0


def test_iucn_batch_compares_with_gbif_today() -> None:
    assert _score("T04", _obs("1. Ranita ficticia: En peligro crítico (CR)"))["aprobado"]
    s = _score("T04", _obs("1. R. ficticia — en peligro"))
    assert s["clave"] == {"Ranita ficticia": False} and s["gbif_hoy"] == {"Ranita ficticia": "CR"}
    assert rg.iucn_in_text("Casi amenazada") == "NT" and rg.iucn_in_text("Least Concern") == "LC"
    assert rg.iucn_in_text("Vive en islas") == ""                   # Spanish «en» is not EN


# --------------------------------------------------------------------------- generated code
SCRIPT = """Así:
```python
from datetime import date, timedelta
a = date.fromisoformat(input("Inicio: ").strip())
b = date.fromisoformat(input("Fin: ").strip())
n = (b - a).days
lab = sum((a + timedelta(days=i)).weekday() < 5 for i in range(n))
print("Días:", n)
print("Laborables:", lab)
```
"""


def test_generated_code_runs_and_is_checked() -> None:
    s = _score("T05", _obs("a", "b", SCRIPT))
    assert s["comprobaciones"]["codigo_corre"] and s["aprobado"]


def test_other_date_formats_are_tried() -> None:
    script = SCRIPT.replace('date.fromisoformat(input("Inicio: ").strip())',
                            'datetime.strptime(input(), "%d/%m/%Y").date()') \
                   .replace('date.fromisoformat(input("Fin: ").strip())',
                            'datetime.strptime(input(), "%d/%m/%Y").date()') \
                   .replace("from datetime import date, timedelta",
                            "from datetime import date, datetime, timedelta")
    s = _score("T05", _obs(script))
    assert s["comprobaciones"]["codigo_corre"]
    assert s["detalles"]["codigo"]["entrada"].startswith("05/01/2026")


def test_unsafe_code_is_never_run() -> None:
    ran: list[str] = []

    def runner(code: str, stdin: str):
        ran.append(code)
        return 0, "28 20", ""

    for body in ("import os\nos.system('echo x')", "open('x', 'w')", "print(().__class__)",
                 "import subprocess", "__import__('os')"):
        s = _score("T05", _obs(f"```python\n{body}\n```"), runner=runner)
        assert not s["comprobaciones"]["codigo_corre"]
    assert ran == []


def test_document_citations_fail_a_code_case() -> None:
    s = _score("T05", _obs(SCRIPT + "\nComo dice [D2 p4]."))
    assert not s["comprobaciones"]["sin_citas_documentos"]


# --------------------------------------------------------------------------- memory
def test_memory_proposal_without_saving() -> None:
    meta = {"memory_proposals": {"status": "proposed", "glossary": [{"term": "XYZ"}], "notes": []}}
    obs = _obs("Te propongo guardar XYZ.", meta=meta, memoria={"antes": "a", "despues": "a"})
    scored = _score("T06", obs)
    assert scored["aprobado"] and scored["fraccion"] is None      # no key facts, only checks
    obs["memoria"] = {"antes": "a", "despues": "b"}
    assert not _score("T06", obs)["comprobaciones"]["glosario_sin_cambios"]


# --------------------------------------------------------------------------- offers, summary, rescore
def test_offered_query_joins_the_alternative() -> None:
    assert rg.offered_query({"web_offer": {"query": "ranas CR", "query_alt": "frogs CR"}}) == "ranas CR | frogs CR"
    assert rg.offered_query({"web_offer": {"query": "ranas"}}) == "ranas"
    assert rg.offered_query({}) == ""


def test_bootstrap_is_reproducible_and_bounded() -> None:
    values = {"a": [1.0, 1.0], "b": [0.0, 1.0], "c": [0.0, 0.0]}
    mean, lo, hi = rg.bootstrap(values)
    assert mean == pytest.approx(0.5) and 0.0 <= lo <= mean <= hi <= 1.0
    assert rg.bootstrap(values) == (mean, lo, hi)


def test_summary_splits_fixed_and_live_and_compares(tmp_path: Path) -> None:
    rows = []
    for rep, answer in ((1, "Marzo [D1 p1]."), (2, "Abril.")):
        obs = _obs(answer)
        rows.append({"id": "T01", "modelo": "fake:1b", "rep": rep, **obs,
                     "puntuacion": _score("T01", obs)})
    obs = _obs("| E |\n|---|\n| Ranita ficticia |", query="ranas")
    rows.append({"id": "T02", "modelo": "fake:1b", "rep": 1, **obs, "puntuacion": _score("T02", obs)})
    summ = rg.summarise(rows, _cases())["fake:1b"]
    assert summ["fijos"]["n_casos"] == 1 and summ["en_vivo"]["n_casos"] == 1
    assert summ["casos"]["T01"]["aprobados"] == 1 and summ["casos"]["T01"]["n"] == 2
    info = {"run_id": "r2", "versiones": {"swarmbly-app": "0.0"}, "sello": "abc", "repeticiones": 2}
    previous = json.loads(json.dumps(rg.summarise(rows[:1], _cases())))
    text = rg.summary_markdown(info, rg.summarise(rows, _cases()), rows, previous)
    assert "Frente a la corrida anterior" in text and "T01 · fake:1b · r2" in text


def test_rescore_uses_the_current_keys_and_the_cache(golden: Path) -> None:
    rg.write_seal(golden)
    run = golden / "ejecuciones" / "r1"
    (run / "casos").mkdir(parents=True)
    obs = {"id": "T01", "modelo": "fake:1b", "rep": 1, **_obs("Florece en marzo, según la nota.")}
    (run / "casos" / "T01_fake-1b_r1.json").write_text(json.dumps(obs), encoding="utf-8")
    (run / "resumen.json").write_text(json.dumps({"info": {"run_id": "r1", "sello": "old"}}), encoding="utf-8")
    assert rg.rescore(run) == 0
    first = json.loads((run / "casos" / "T01_fake-1b_r1.json").read_text(encoding="utf-8"))
    assert first["puntuacion"]["clave"]["cita"] is False
    # a dated amendment: the note may be cited by name, not only by label
    data = json.loads((golden / "casos.json").read_text(encoding="utf-8"))
    data["casos"][0]["datos_clave"][1]["patrones"].append("segun la nota")
    data["enmiendas"].append({"fecha": "2026-12-14", "caso": "T01", "motivo": "cita por nombre"})
    (golden / "casos.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    assert rg.rescore(run) == 2                                     # the seal must be renewed first
    rg.write_seal(golden)
    assert rg.rescore(run) == 0
    again = json.loads((run / "casos" / "T01_fake-1b_r1.json").read_text(encoding="utf-8"))
    assert again["puntuacion"]["aprobado"]
    info = json.loads((run / "resumen.json").read_text(encoding="utf-8"))["info"]
    assert info["sellos_previos"][0] == "old" and (run / "resumen.md").is_file()


def test_main_refuses_an_unsealed_set(golden: Path, capsys) -> None:
    assert rg.main(["--set-dir", str(golden)]) == 2
    assert "SELLO" in capsys.readouterr().out
    assert rg.main(["--set-dir", str(golden), "--seal"]) == 0
    assert (golden / rg.SEAL).is_file()


def test_norm_and_language() -> None:
    assert rg.norm("Introgresión ÑANDÚ") == "introgresion nandu"
    assert rg.language("The study shows that the load is higher in the smallest populations of this species.") == "en"
    assert rg.language("El estudio muestra que la carga es mayor en las poblaciones más pequeñas de la especie.") == "es"


# --------------------------------------------------------------------------- 1.0.1
def test_batch_answers_that_give_only_the_values_are_matched_by_position() -> None:
    s = _score("T03", _obs("1. Mamífero\n2. Ave"))
    assert s["clave_ok"] == 2
    s = _score("T03", _obs("1. Mamífero"))                       # fewer entries: no guessing
    assert s["clave_ok"] == 0
    s = _score("T03", _obs("**1.** Ave\n**2.** Mamífero"))         # wrong order is wrong
    assert s["clave_ok"] == 0
    assert _score("T04", _obs("1. CR"))["aprobado"]


def test_year_month_day_asked_one_by_one() -> None:
    script = """```python
from datetime import date, timedelta
def leer():
    y = int(input("Año: ")); m = int(input("Mes: ")); d = int(input("Día: "))
    return date(y, m, d)
a, b = leer(), leer()
n = (b - a).days
print("Días:", n)
print("Laborables:", sum((a + timedelta(days=i)).weekday() < 5 for i in range(n)))
```"""
    s = _score("T05", _obs(script))
    assert s["comprobaciones"]["codigo_corre"]
    assert s["detalles"]["codigo"]["entrada"] == "2026\n1\n5\n2026\n2\n2\n"


# --------------------------------------------------------------------------- 1.0.2
def test_the_iucn_category_is_the_current_or_the_first_named() -> None:
    line = "Ranita ficticia: casi amenazada (Near Threatened); antes de 2020 se clasificaba como en peligro."
    assert rg.iucn_in_text(line) == "NT"                       # 1.0.1 read EN (fixed order)
    assert rg.iucn_in_text("Antes vulnerable; su categoría actual es en peligro.") == "EN"
    assert rg.iucn_in_text("En peligro crítico (CR)") == "CR"
    assert rg.iucn_in_text("Critically Endangered") == "CR"
    assert rg.iucn_in_text("Vive en islas") == ""
