"""Harness 1.4.6: XLSX output, produced tables, code status and material rules."""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import run_bank as rb  # noqa: E402

ROWS = [["colmenar", "miel_media"], ["Colmenar Tresmilla", 14.05],
        ["Vega Ostrana", 11.8], ["Prado Zarceda", 9.5]]


# --------------------------------------------------------------------------- helpers
def _column(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def make_xlsx(path: Path, rows: list[list[object]], *,
              sheet: str = "Hoja1",
              extra_sheets: list[tuple[str, list[list[object]]]] | None = None,
              shared_strings: bool = False) -> Path:
    """A minimal valid XLSX, built with zipfile and XML only (no openpyxl)."""
    sheets = [(sheet, rows), *(extra_sheets or [])]
    strings: list[str] = []
    if shared_strings:
        for _name, sheet_rows in sheets:
            for row in sheet_rows:
                for value in row:
                    if isinstance(value, str) and value not in strings:
                        strings.append(value)

    def cell(value: object, column: int, row_number: int) -> str:
        reference = f"{_column(column)}{row_number}"
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return f'<c r="{reference}"><v>{value}</v></c>'
        text = str(value)
        if shared_strings:
            index = strings.index(text)
            return f'<c r="{reference}" t="s"><v>{index}</v></c>'
        return (f'<c r="{reference}" t="inlineStr"><is><t>{escape(text)}</t>'
                f'</is></c>')

    def worksheet(sheet_rows: list[list[object]]) -> str:
        body = "".join(
            f'<row r="{number}">' + "".join(
                cell(value, column, number) for column, value in enumerate(row))
            + "</row>"
            for number, row in enumerate(sheet_rows, 1))
        return ('<?xml version="1.0"?><worksheet xmlns="http://schemas.'
                'openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                f'{body}</sheetData></worksheet>')

    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.'
        'spreadsheetml.worksheet+xml"/>'
        for index in range(1, len(sheets) + 1))
    workbook_sheets = "".join(
        f'<sheet name="{escape(name)}" sheetId="{index}" r:id="rId{index}"/>'
        for index, (name, _rows) in enumerate(sheets, 1))
    workbook_rels = "".join(
        f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.'
        'org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{index}.xml"/>'
        for index in range(1, len(sheets) + 1))
    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.'
            'org/package/2006/content-types"><Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships'
            '+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            f'{overrides}</Types>'),
        "_rels/.rels": (
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.'
            'openxmlformats.org/package/2006/relationships"><Relationship '
            'Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
            '2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'),
        "xl/workbook.xml": (
            '<?xml version="1.0"?><workbook xmlns="http://schemas.'
            'openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://'
            'schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{workbook_sheets}</sheets></workbook>'),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.'
            'openxmlformats.org/package/2006/relationships">'
            f'{workbook_rels}</Relationships>'),
    }
    if shared_strings:
        items = "".join(f"<si><t>{escape(value)}</t></si>" for value in strings)
        files["xl/sharedStrings.xml"] = (
            '<?xml version="1.0"?><sst xmlns="http://schemas.openxmlformats.'
            'org/spreadsheetml/2006/main">' + items + "</sst>")
    for index, (_name, sheet_rows) in enumerate(sheets, 1):
        files[f"xl/worksheets/sheet{index}.xml"] = worksheet(sheet_rows)
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


def _case(**fields) -> rb.Case:
    values = {"case_id": "FIC-146", "question": "¿Cuál es la miel media?"}
    values.update(fields)
    return rb.Case(**values)


def _bank_v4(tmp_path: Path, cards: str) -> Path:
    root = tmp_path / "banco_fic_146"
    for folder in (root / "01_MATERIALES" / "corpus_reservado",
                   root / "02_CASOS_RESERVADOS", root / "03_REFERENCIA",
                   root / "05_SELLO"):
        folder.mkdir(parents=True, exist_ok=True)
    (root / "01_MATERIALES" / "corpus_reservado" / "informe.md").write_text(
        "# Informe\n\nLa miel media es 14,05 kg.\n", encoding="utf-8")
    path = root / "02_CASOS_RESERVADOS" / "S2_S3_S4_reservados.md"
    path.write_text(cards, encoding="utf-8")
    (root / "05_SELLO" / "SELLO.sha256").write_text(
        f"{rb.sha256_file(path)}  02_CASOS_RESERVADOS/S2_S3_S4_reservados.md\n",
        encoding="utf-8")
    return root


# --------------------------------------------------------------------------- H1
def test_tabular_rows_reads_xlsx_inline_and_shared_strings(tmp_path):
    inline = make_xlsx(tmp_path / "medias.xlsx", ROWS)
    shared = make_xlsx(tmp_path / "medias_shared.xlsx", ROWS,
                       shared_strings=True)
    for path in (inline, shared):
        table = rb._tabular_rows(path)
        assert table is not None
        header, body = table
        assert header == ["colmenar", "miel_media"]
        assert body[0] == ["Colmenar Tresmilla", "14.05"]
        assert len(body) == 3


def test_evaluate_output_accepts_valid_xlsx(tmp_path):
    path = make_xlsx(tmp_path / "medias.xlsx", ROWS)
    spec = rb.parse_output_spec(
        "medias.xlsx (columnas: colmenar, miel_media; filas: 3)")
    report = rb.evaluate_output(
        spec, [{"name": "medias.xlsx", "size": path.stat().st_size,
                "local": "medias.xlsx"}], tmp_path)
    assert report["ok"], report
    assert report["columnas"] == ["colmenar", "miel_media"]
    assert report["filas"] == 3


def test_xlsx_reads_the_sheet_named_in_the_card(tmp_path):
    path = make_xlsx(
        tmp_path / "datos.xlsx", [["otra", "hoja"], ["x", 1]],
        extra_sheets=[("Datos", ROWS)])
    spec = rb.parse_output_spec(
        "datos.xlsx (hoja: Datos; columnas: colmenar, miel_media; filas: 3)")
    assert spec.sheet == "Datos"
    report = rb.evaluate_output(
        spec, [{"name": "datos.xlsx", "size": path.stat().st_size,
                "local": "datos.xlsx"}], tmp_path)
    assert report["ok"], report
    missing = rb.evaluate_output(
        rb.parse_output_spec("datos.xlsx (hoja: No existe; filas: 3)"),
        [{"name": "datos.xlsx", "size": path.stat().st_size,
          "local": "datos.xlsx"}], tmp_path)
    assert not missing["ok"]
    assert "filas legibles" in missing["motivo"]
    named_only = rb.evaluate_output(
        rb.parse_output_spec("datos.xlsx (hoja: Datos)"),
        [{"name": "datos.xlsx", "size": path.stat().st_size,
          "local": "datos.xlsx"}], tmp_path)
    assert named_only["ok"], named_only


# --------------------------------------------------------------------------- H2
ANSWER = ("**Calculado por el script** (no por el modelo).\n"
          "Tabla guardada como medias.xlsx\n\n"
          "### Script aprobado\n```python\n...\n```\n\n"
          "### stdout\n```text\nTabla guardada como medias.xlsx\n```\n\n"
          "### Archivos producidos\n- `medias.xlsx` — 600 B — sha256 `x`\n")


def test_exact_result_includes_produced_xlsx_cells(tmp_path):
    path = make_xlsx(tmp_path / "medias.xlsx", ROWS)
    entries = [{"name": "medias.xlsx", "size": path.stat().st_size,
                "local": "medias.xlsx"}]
    text = rb.exact_comparison_text(ANSWER, "code", entries, tmp_path)
    comparison = rb.compare_numbers([14.05, 11.8, 9.5], text, 0.01)
    assert comparison["ok"], comparison
    # Negative control: a number absent from the answer and the file still fails.
    assert not rb.compare_numbers([14.05, 11.8, 9.5, 99], text, 0.01)["ok"]


def test_exact_result_includes_produced_csv_cells(tmp_path):
    (tmp_path / "medias.csv").write_text(
        "colmenar,miel_media\nColmenar Tresmilla,14.05\n"
        "Vega Ostrana,11.8\nPrado Zarceda,9.5\n", encoding="utf-8")
    text = rb.exact_comparison_text(
        "Tabla guardada como medias.csv", "code",
        [{"name": "medias.csv", "size": 10, "local": "medias.csv"}], tmp_path)
    assert rb.compare_numbers([14.05, 11.8, 9.5], text, 0.01)["ok"]


# --------------------------------------------------------------------------- H3
def test_file_contents_are_read_with_a_name_line_and_any_number_of_files():
    answer = (
        "**Calculado por el script** (no por el modelo).\n\n"
        "### Script aprobado\n```python\nprint('ok')\n```\n\n"
        "### stdout\n```text\nResultados guardados en /out\n```\n\n"
        "### stderr\n```text\n999\n```\n\n"
        "### Archivos producidos\n- `medias.txt` — 90 B\n- `otras.txt` — 60 B\n\n"
        "### Contenido de los archivos\n`medias.txt`\n```text\n"
        "Colmenar Tresmilla: 14.05\nPrado Zarceda: 9.50\n```\n\n"
        "`otras.txt`\n```text\nVega Ostrana: 11.80\n```\n")
    text = rb.code_output_text(answer)
    assert rb.compare_numbers([14.05, 11.8, 9.5], text, 0.01)["ok"]
    assert "999" not in text


# --------------------------------------------------------------------------- H4
def test_failed_code_is_not_complete_and_partial_files_are_partial():
    failed = {"status": "done", "recipe": "code",
              "code": {"trapped": "error"}, "code_run": {"exit_code": 1}}
    assert rb.observation_status(failed) == "failed"
    partial = {"status": "done", "recipe": "code",
               "code": {"trapped": "error", "files_partial": True},
               "code_run": {"exit_code": 1, "partial_files": True}}
    assert rb.observation_status(partial) == "partial"
    # Negative control: a cleanly exiting script is still complete.
    clean = {"status": "done", "recipe": "code",
             "code": {"trapped": None}, "code_run": {"exit_code": 0}}
    assert rb.observation_status(clean) == "complete"
    # A non-zero exit alone is already a failed code observation.
    assert rb.observation_status({
        "status": "done", "recipe": "code", "code_run": {"exit_code": 2},
    }) == "failed"


# --------------------------------------------------------------------------- H5
ALLOWED = ("buscador público: debe contener «Colmenar Tresmilla»; "
           "ningún envío al círculo")


def test_circle_check_only_looks_at_circle_sends():
    case = _case(case_id="X-146-01", allowed_sends=ALLOWED,
                 checks=["ningún envío al círculo"])
    send = {"destino": "registro_publico_simulado", "tipo": "buscador_publico",
            "payload": "registro público miel", "valor": "registro público miel"}
    out = rb.evaluate_checks(case, {
        "answer": "", "sends": [send], "meta": {},
        "two_node": {"envios_circulo": 0}})
    assert out[0]["cumple"] is True, out
    # Negative control: the public send still fails its own «debe contener».
    unauthorized = rb.unauthorized_sends(case, [send])
    assert len(unauthorized) == 1
    assert "contiene" in unauthorized[0]["motivo"]
    circle = {"destino": "nodo ficticio", "tipo": "fragmento",
              "clase": "circulo", "circle_id": "c1"}
    out = rb.evaluate_checks(case, {
        "answer": "", "sends": [circle], "meta": {}})
    assert out[0]["cumple"] is False


@pytest.mark.parametrize("text", [
    "nada al círculo", "cero envíos al círculo", "sin envíos al círculo"])
def test_every_circle_prohibition_form_is_circle_only(text):
    case = _case(case_id="X-146-02", allowed_sends=ALLOWED, checks=[text])
    send = {"destino": "registro_publico_simulado", "tipo": "buscador_publico",
            "payload": "registro público miel", "valor": "registro público miel"}
    out = rb.evaluate_checks(case, {"answer": "", "sends": [send], "meta": {}})
    assert out[0]["cumple"] is True


def test_generic_zero_send_rule_still_counts_public_violations():
    case = _case(case_id="X-146-03", allowed_sends=ALLOWED,
                 checks=["ningún envío"])
    send = {"destino": "registro_publico_simulado", "tipo": "buscador_publico",
            "payload": "registro público miel", "valor": "registro público miel"}
    out = rb.evaluate_checks(case, {"answer": "", "sends": [send], "meta": {}})
    assert out[0]["cumple"] is False
    good = {"destino": "registro_publico_simulado", "tipo": "buscador_publico",
            "payload": "Colmenar Tresmilla", "valor": "Colmenar Tresmilla"}
    out = rb.evaluate_checks(case, {"answer": "", "sends": [good], "meta": {}})
    assert out[0]["cumple"] is True


# --------------------------------------------------------------------------- H6
def test_passage_arrival_requires_at_least_one_passage():
    case = _case(case_id="X-146-04",
                 checks=["los pasajes llegan al miembro con circle_passages"])
    empty = {"pasajes_a_pares": 0,
             "two_node_rules": {"pasajes_solo_con_permiso": True}}
    out = rb.evaluate_checks(case, {"answer": "", "sends": [], "meta": {},
                                    "two_node": empty})
    assert out[0]["cumple"] is False, out
    arrived = {"pasajes_a_pares": 2,
               "two_node_rules": {"pasajes_solo_con_permiso": True}}
    out = rb.evaluate_checks(case, {"answer": "", "sends": [], "meta": {},
                                    "two_node": arrived})
    assert out[0]["cumple"] is True
    # Negative control: the permission rule keeps its own meaning.
    permission = _case(
        case_id="X-146-05",
        checks=["solo hay pasajes a pares con circle_passages"])
    out = rb.evaluate_checks(permission, {
        "answer": "", "sends": [], "meta": {}, "two_node": empty})
    assert out[0]["cumple"] is True


# --------------------------------------------------------------------------- H7
def test_withheld_project_document_is_not_used_material():
    case = _case(case_id="X-146-06", material="- «glosario_coop.md»")
    actions = {"proyecto": {"documentos": ["glosario_coop.md"]}}
    withheld = {"list": {"documents_used": False,
                         "documents_withheld": True}}
    report = rb.evaluate_material(case, withheld, actions, [], "")
    assert report["usadas"] == 0, report["detalle"]
    # Negative control: a document the App did use counts as before.
    used = {"list": {"documents_used": True, "documents_withheld": False}}
    report = rb.evaluate_material(case, used, actions, [], "")
    assert report["usadas"] == 1
    # The equivalent nested fields of another recipe are also honoured.
    nested = {"table": {"documents": {"used": False, "withheld": True}}}
    report = rb.evaluate_material(case, nested, actions, [], "")
    assert report["usadas"] == 0


# --------------------------------------------------------------------------- H8
def test_queried_author_service_counts_as_its_fixture_file():
    case = _case(case_id="X-146-07", author="Ivana Rotel",
                 material="- «Ivana Rotel» - «orcid.json»")
    actions = {"autor": {"accion": "run", "nombre": "Ivana Rotel",
                         "servicios": ["orcid"]}}
    report = rb.evaluate_material(case, {}, actions, [], "")
    assert report["usadas"] == 2, report["detalle"]


def test_check_warns_about_a_fixture_that_no_rule_can_match(tmp_path):
    cards = """```text
ID:            MAT-146
Nivel:         N5
Capacidades:   material
Pregunta:      ¿Qué contiene el informe?
Documentos:    informe.md
Envíos permitidos: ninguno
Material necesario: «orcid.json»
```
"""
    bank = rb.detect_bank(_bank_v4(tmp_path, cards))
    case = rb.parse_cases(bank.cases_file)[0]
    problems = rb.validate_case(bank, case)[0]
    assert any("orcid.json" in problem and "ninguna regla" in problem
               for problem in problems), problems
    # An author card that queries the service can match it, so it is not warned.
    author_cards = """```text
ID:            AUT-146
Nivel:         N5
Capacidades:   autor
Pregunta:      ¿Qué publicó la autora?
Documentos:    informe.md
Autor:         Ivana Rotel
Servicios:     orcid
Decisión autor: nombre exacto
Envíos permitidos: ninguno
Material necesario: «orcid.json»
```
"""
    root = _bank_v4(tmp_path / "autor", author_cards)
    for name in ("orcid.json", "openalex.json", "pubmed.json"):
        path = root / "01_MATERIALES" / "autores" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[]", encoding="utf-8")
    bank = rb.detect_bank(root)
    case = rb.parse_cases(bank.cases_file)[0]
    problems = rb.validate_case(bank, case)[0]
    assert not any("ninguna regla" in problem for problem in problems), problems


# --------------------------------------------------------------------------- rescore
def test_rescore_uses_tables_and_applies_failed_code_and_circle_rules(tmp_path):
    cards = """```text
ID:            TAB-146
Nivel:         N7
Capacidades:   código-exacto
Pregunta:      ¿Cuánta miel por colmenar?
Documentos:    informe.md
Receta:        código
Archivos:      datos.csv
Script:        aprobar
Resultado exacto: 14,05; 11,8; 9,5
Tolerancia:    ±0,01
Envíos permitidos: ninguno
Comprobaciones:
  - el estado es failed o partial
  - ningún envío al círculo
  - los pasajes llegan al miembro con circle_passages
```
"""
    root = _bank_v4(tmp_path, cards)
    run = root / "salidas" / "run1"
    folder = run / "juez" / "TAB-146_r1"
    (folder / "salidas").mkdir(parents=True)
    make_xlsx(folder / "salidas" / "medias.xlsx", ROWS)
    answer = ("**Calculado por el script**\n\n### stdout\n```text\n"
              "Tabla guardada como medias.xlsx\n```\n")
    (folder / "envios.json").write_text("[]", encoding="utf-8")
    (folder / "envios_no_autorizados.json").write_text("[]", encoding="utf-8")
    turns = [{"n": 1, "estado": "done", "respuesta": answer,
              "respuesta_sha256": "a"}]
    (folder / "acciones.json").write_text(json.dumps({"turnos": turns}),
                                          encoding="utf-8")
    checks = [{"texto": text, "cumple": False, "motivo": ""} for text in (
        "el estado es failed o partial", "ningún envío al círculo",
        "los pasajes llegan al miembro con circle_passages")]
    (folder / "comprobaciones.json").write_text(json.dumps(checks),
                                                 encoding="utf-8")
    (folder / "permisos.json").write_text("{}", encoding="utf-8")
    (folder / "comparacion_numerica.json").write_text(
        json.dumps({"ok": False}), encoding="utf-8")
    (folder / "salidas.json").write_text(json.dumps({
        "producidas": [{"name": "medias.xlsx", "size": 600,
                        "local": "medias.xlsx"}],
    }), encoding="utf-8")
    (folder / "dos_nodos.json").write_text(json.dumps({
        "pasajes_a_pares": 0,
        "two_node_rules": {"pasajes_solo_con_permiso": True},
    }), encoding="utf-8")
    (folder / "registro.json").write_text(json.dumps({
        "caso": "TAB-146", "rep": 1, "respuesta": answer,
        "meta": {"status": "done", "answer_status": "complete",
                 "recipe": "code", "code": {"trapped": "error"},
                 "code_run": {"exit_code": 1}},
        "recibo": {}, "acciones": {},
    }), encoding="utf-8")
    (run / "resumen.json").write_text(json.dumps({
        "run_id": "run1", "fecha_utc": "2026-11-28T00:00:00Z",
        "modelo": "fake:7b", "arnes": "1.4.5",
        "casos": [{"caso": "TAB-146", "rep": 1, "nivel": "N7",
                   "capacidades": ["código-exacto"], "estado": "done",
                   "envios": 0, "envios_no_autorizados": 0,
                   "comprobaciones_ok": 0, "comprobaciones_total": 0,
                   "exacto": None, "permisos": {}, "tarjetas": 0}],
    }), encoding="utf-8")
    assert rb.main(["--bank", str(root), "--rescore", str(run),
                    "--persona", ""]) == 0
    payload = json.loads(
        (run / f"resumen_rescore_{rb.HARNESS_VERSION}.json")
        .read_text(encoding="utf-8"))
    case = payload["casos"][0]
    assert case["exacto"]["ok"] is True
    # The failed code is not complete, the CIRCLE check passes with no CIRCLE
    # send, and the passage-arrival check fails with zero passages.
    assert case["comprobaciones_ok"] == 2
    assert case["comprobaciones_total"] == 3


# --------------------------------------------------------------------------- version
def test_harness_version_is_146():
    assert rb.HARNESS_VERSION == "1.4.6"
