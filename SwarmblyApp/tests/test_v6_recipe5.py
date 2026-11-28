"""Recipe 5 defects A5 (decimal comma), A12 (cancel message), A16 (stdout/XLSX)."""

from __future__ import annotations

import threading
from pathlib import Path

from swarmbly_app import recipes
from swarmbly_app.chat import ChatService
from test_recipe_code_xlsx import write_xlsx

from _v6_material import CSV_COMMA, CSV_POINT, CSV_THOUSANDS, PUBLIC_A, PUBLIC_C


def _sample(tmp_path: Path, name: str, text: str) -> dict:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return recipes.sample_csv(path)


# -- A5: decimal comma ---------------------------------------------------------------

def test_a5_sample_detects_the_semicolon_and_the_decimal_comma(tmp_path):
    sample = _sample(tmp_path, "cosecha.csv", CSV_COMMA)
    assert sample["delimiter"] == ";"
    assert sample["decimal"] == ","


def test_a5_read_example_declares_decimal_comma(tmp_path):
    sample = _sample(tmp_path, "cosecha.csv", CSV_COMMA)
    line = recipes._code_read_example("cosecha.csv", sample)
    assert 'decimal=","' in line, line


def test_a5_prompt_mentions_the_decimal_mark(tmp_path):
    sample = _sample(tmp_path, "cosecha.csv", CSV_COMMA)
    prompt = recipes.build_code_prompt(
        "¿Cuál es la miel media por colmenar?",
        [{"name": "cosecha.csv", "size_bytes": len(CSV_COMMA)}], [sample])
    assert "decimal" in prompt.lower(), prompt


def test_a5_decimal_point_files_are_unchanged(tmp_path):
    sample = _sample(tmp_path, "cosecha.csv", CSV_POINT)
    assert "decimal" not in sample
    line = recipes._code_read_example("cosecha.csv", sample)
    assert 'decimal=' not in line
    assert line == 'pd.read_csv("/data/cosecha.csv", sep=";")'


def test_a5_thousands_dot_with_decimal_comma_is_declared(tmp_path):
    sample = _sample(tmp_path, "cosecha.csv", CSV_THOUSANDS)
    assert sample["thousands"] == "."
    line = recipes._code_read_example("cosecha.csv", sample)
    assert 'thousands="."' in line, line


# -- A12: cancelling a script leaves a message ---------------------------------------

class _DB:
    def __init__(self):
        self.messages = []

    def add_message(self, conversation_id, role, content, meta=None, **kw):
        self.messages.append((conversation_id, role, content, meta))
        return {"id": f"m{len(self.messages)}"}

    def touch_conversation(self, *a, **k):
        pass


class _Bus:
    def __init__(self):
        self.events = []

    def publish(self, name, **kw):
        self.events.append((name, kw))


class _CancelFake:
    def __init__(self):
        self._code_lock = threading.Lock()
        self._code_proposals = {
            "p1": {"proposal_id": "p1", "status": "proposed",
                   "conversation_id": "c1", "question": "Suma la miel de mayo.",
                   "lang": "es", "mode": "local", "model": "fake:1b"}}
        self.db = _DB()
        self.bus = _Bus()

    def _changed(self, *a, **k):
        pass


def test_a12_cancel_leaves_a_localised_assistant_message():
    fake = _CancelFake()
    out = ChatService.cancel_code(fake, "p1")
    assert out["cancelled"] is True
    assistant = [m for m in fake.db.messages if m[1] == "assistant"]
    assert assistant, fake.db.messages
    assert "cancel" in assistant[0][2].lower()
    assert "no se ejecutó nada" in assistant[0][2]
    assert fake._code_proposals["p1"]["status"] == "cancelled"
    done = [event for event in fake.bus.events if event[0] == "chat.done"]
    assert done and done[0][1]["message_id"] == "m1"


def test_a12_cancelling_twice_does_not_duplicate_the_message():
    fake = _CancelFake()
    ChatService.cancel_code(fake, "p1")
    ChatService.cancel_code(fake, "p1")
    assert len(fake.db.messages) == 1


# -- A16: the header and the XLSX preview -------------------------------------------

class _CodeFake:
    _code_clip = staticmethod(ChatService._code_clip)
    _code_platform_guard = staticmethod(ChatService._code_platform_guard)

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir

    def _code_trap_text(self, trapped, lang):
        return ChatService._code_trap_text(self, trapped, lang)

    def _code_limits_payload(self):
        return {}

    def _code_cfg(self):
        return {"max_corrections": 2}

    def code_output_path(self, run_id, name):
        return self.out_dir / name

    def _code_previews(self, run_id, files):
        return ChatService._code_previews(self, run_id, files)


STDOUT = (f"Miel media de {PUBLIC_A}: 14.05\n"
          f"Miel media de Prado Zarceda: 9.5\n"
          f"Miel media de Vega Ostrana: 11.8\n")


def _answer(tmp_path: Path, stdout: str, files: list[dict]) -> tuple[str, dict]:
    proposal = {"question": "¿Cuál es la miel media por colmenar?",
                "script": "print(1)", "script_sha256": "x",
                "proposal_id": "p1", "lang": "es", "files": [], "inputs": []}
    data = {"stdout": stdout, "stderr": "", "trapped": None, "files": files,
            "run_id": "r1", "exit_code": 0}
    return ChatService._code_answer(_CodeFake(tmp_path), proposal, data, [])


def test_a16_header_shows_every_result_line(tmp_path):
    content, _meta = _answer(tmp_path, STDOUT, [])
    head = content.split("\n### ")[0]
    assert "Calculado por el script" in head
    assert PUBLIC_A in head and "Prado Zarceda" in head and "Vega Ostrana" in head


def test_a16_header_caps_at_twelve_lines(tmp_path):
    many = "\n".join(f"resultado {n}" for n in range(1, 15)) + "\n"
    content, _meta = _answer(tmp_path, many, [])
    head = content.split("\n### ")[0]
    assert "resultado 12" in head
    assert "resultado 13" not in head
    assert "…" in head


def test_a16_a_produced_xlsx_is_previewed(tmp_path):
    write_xlsx(tmp_path / "medias.xlsx", {"Hoja1": [
        ["colmenar", "miel_media"],
        [PUBLIC_A, 14.05], [PUBLIC_C, 9.5], ["Vega Ostrana", 11.8],
    ]})
    content, _meta = _answer(tmp_path, "Guardado en medias.xlsx\n",
                             [{"name": "medias.xlsx", "size": 100, "sha256": "y"}])
    assert "### Contenido de los archivos" in content
    assert "`medias.xlsx`" in content
    assert "colmenar | miel_media" in content
    assert PUBLIC_A in content


def test_a16_xlsx_preview_stops_at_ten_rows(tmp_path):
    rows = [["colmenar", "miel_media"]]
    rows += [[f"Fila {n}", n] for n in range(1, 15)]
    write_xlsx(tmp_path / "medias.xlsx", {"Hoja1": rows})
    preview = ChatService._code_previews(
        _CodeFake(tmp_path), "r1",
        [{"name": "medias.xlsx", "size": 100, "sha256": "y"}])
    text = preview[0][1]
    assert "Fila 10" in text and "Fila 11" not in text
