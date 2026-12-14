"""T15.2: a reasoning model that spends its budget, and simple requests.

On the golden set (14 December 2026) qwen3.5:9b spent its whole reasoning
budget and wrote nothing in 20 of 75 answers, most of them the simplest
(capitals, IUCN categories, animal classes). ``model.think_fallback`` asks
once more without reasoning; ``model.think_skip_simple`` turns reasoning off
for batches and one short sentence. Both off reproduce 0.9.0b1. All material
is fictitious.
"""
from __future__ import annotations

import json

import httpx
import pytest

from swarmbly_app import chat as chat_mod
from swarmbly_app import test_hosts
from swarmbly_app.inference import thinking
from swarmbly_app.inference.base import BackendError
from swarmbly_app.inference.ollama import OllamaBackend
from tests.conftest import FakeBackend

ONLY_THINKS = [{"message": {"thinking": "pienso y pienso"}},
               {"done": True, "done_reason": "length", "eval_count": 2048}]
ANSWERS = [{"message": {"content": "Canberra."}}, {"done": True, "done_reason": "stop"}]

BATCH = ("Para cada uno de los siguientes países, indica solo el nombre de su capital:\n"
         "1. Rivania\n2. Costa Brava del Norte\n3. Isla Pequeña\n4. Montebajo")


@pytest.fixture(autouse=True)
def _default_switches():
    thinking.configure({})
    yield
    thinking.configure({})


def _ollama(monkeypatch, *responses):
    """A mock Ollama that answers each call with the next canned stream."""
    payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        lines = responses[min(len(payloads), len(responses)) - 1]
        return httpx.Response(200, text="\n".join(json.dumps(x) for x in lines) + "\n")

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(test_hosts, "httpx_client",
                        lambda **kw: httpx.Client(transport=transport, **kw))
    monkeypatch.setattr("swarmbly_app.egress.check_call", lambda *a, **k: None)
    backend = OllamaBackend(url="http://127.0.0.1:11434")
    monkeypatch.setattr(backend, "remote_host", lambda model: "")
    monkeypatch.setattr(backend, "_model_thinks", lambda model: True)
    return backend, payloads


# --- model.think_fallback -----------------------------------------------------

def test_an_exhausted_budget_is_answered_again_without_reasoning(monkeypatch):
    backend, payloads = _ollama(monkeypatch, ONLY_THINKS, ANSWERS)
    events: list[dict] = []
    seen: list[str] = []
    token, sink = thinking.set_events(events), thinking.set_sink(seen.append)
    try:
        result = backend.stream_chat([{"role": "user", "content": "x"}],
                                     model="pensador:9b", max_tokens=512)
    finally:
        thinking.reset_sink(sink)
        thinking.reset_events(token)
    assert result.text == "Canberra."
    assert len(payloads) == 2
    assert "think" not in payloads[0] or payloads[0]["think"] is not False
    assert payloads[1]["think"] is False
    assert payloads[1]["options"]["num_predict"] == 512       # no reasoning budget the second time
    assert result.meta["think_fallback"] is True
    assert result.meta["thinking_chars"] == len("pienso y pienso")
    assert events == [{"kind": "fallback", "model": "pensador:9b", "finish": "length",
                       "thinking_chars": len("pienso y pienso")}]
    assert "".join(seen) == "pienso y pienso"                 # the reasoning stays visible


def test_fallback_off_keeps_the_old_failure(monkeypatch):
    thinking.configure({"think_fallback": False})
    backend, payloads = _ollama(monkeypatch, ONLY_THINKS, ANSWERS)
    with pytest.raises(BackendError, match="thinking_exhausted"):
        backend.stream_chat([{"role": "user", "content": "x"}], model="pensador:9b")
    assert len(payloads) == 1


def test_the_fallback_is_tried_once(monkeypatch):
    backend, payloads = _ollama(monkeypatch, ONLY_THINKS, ONLY_THINKS)
    with pytest.raises(BackendError, match="thinking_exhausted"):
        backend.stream_chat([{"role": "user", "content": "x"}], model="pensador:9b")
    assert len(payloads) == 2


# --- model.think_skip_simple: which requests ------------------------------------

@pytest.mark.parametrize("text, reason", [
    (BATCH, "batch"),
    ("Para cada una de las siguientes especies, indica solo su categoría en la Lista Roja:\n"
     "1. Ranita ficticia\n2. Sapito inventado\n3. Gecko imaginario", "batch"),
    ("¿Cuál es la capital de Rivania?", "short"),
    ("¿Qué es un cucuyo?", "short"),
])
def test_simple_requests(text, reason):
    assert chat_mod.simple_request_reason(text) == reason


@pytest.mark.parametrize("text, kw", [
    ("¿Qué dicen mis notas sobre la parcela Q7?", {}),
    ("What does the Rivas paper say in the documents?", {}),
    ("¿Cuál es mi nombre?", {}),
    ("Dame un script en python que sume dos números", {}),
    ("¿Qué diferencia hay entre una rana y un sapo?", {}),
    ("¿Y eso?", {}),
    ("Escribe un ensayo de 500 palabras sobre las ranas", {}),
    ("¿Cuál es la capital de Rivania?", {"web_query": "capital Rivania"}),
    ("¿Cuál es la capital de Rivania?", {"recipe": "documents"}),
    ("¿Cuál es la capital de Rivania?", {"special": True}),
    ("Explica con detalle cómo se forman las islas volcánicas del océano Pacífico y por qué "
     "unas son más antiguas que otras.", {}),
])
def test_requests_that_keep_the_configured_reasoning(text, kw):
    assert chat_mod.simple_request_reason(text, **kw) == ""


# --- model.think_skip_simple: through the chat ----------------------------------

class ModeRecorder(FakeBackend):
    """Records the chat's reasoning mode each call sees."""

    def __init__(self) -> None:
        super().__init__(reply="1. Ciudad Uno")
        self.modes: list[bool | None] = []

    def stream_chat(self, messages, **kw):
        self.modes.append(thinking.mode())
        return super().stream_chat(messages, **kw)


def _send(app_state, text: str, **kw) -> tuple[ModeRecorder, dict]:
    fake = ModeRecorder()
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation()["id"]
    app_state.chat.send(conv, text, run_async=False, **kw)
    msg = [m for m in app_state.chat.db.get_messages(conv) if m["role"] == "assistant"][-1]
    return fake, msg


def test_a_simple_batch_is_answered_without_reasoning(app_state):
    fake, msg = _send(app_state, BATCH)
    assert fake.modes and all(m is False for m in fake.modes)
    assert msg["meta"]["think_skipped"] == "batch"


def test_a_document_question_keeps_the_configured_reasoning(app_state):
    fake, msg = _send(app_state, "¿Qué dicen mis notas sobre la parcela Q7 y su cosecha?")
    assert fake.modes and all(m is None for m in fake.modes)
    assert "think_skipped" not in msg["meta"]


def test_the_chat_reasoning_switch_wins(app_state):
    fake, msg = _send(app_state, BATCH, think=True)
    assert fake.modes and all(m is True for m in fake.modes)
    assert "think_skipped" not in msg["meta"]


def test_skip_simple_off_reproduces_the_old_behaviour(app_state):
    app_state.config.update({"model.think_skip_simple": False})
    fake, msg = _send(app_state, BATCH)
    assert fake.modes and all(m is None for m in fake.modes)
    assert "think_skipped" not in msg["meta"]


def test_a_fallback_is_recorded_in_the_answer(app_state):
    class Exhausting(FakeBackend):
        def stream_chat(self, messages, **kw):
            thinking.note({"kind": "fallback", "model": "pensador:9b", "finish": "length"})
            return super().stream_chat(messages, **kw)

    fake = Exhausting(reply="Respuesta.")
    app_state.backends.resolve = lambda config=None: fake
    conv = app_state.chat.create_conversation()["id"]
    app_state.chat.send(conv, "Explica con detalle cómo se forman las islas volcánicas y por qué "
                              "unas son más antiguas que otras.", run_async=False)
    msg = [m for m in app_state.chat.db.get_messages(conv) if m["role"] == "assistant"][-1]
    assert msg["meta"]["status"] == "done"
    assert msg["meta"]["thinking_fallback"] >= 1


def test_settings_are_registered():
    from swarmbly_app import config as cfg
    assert cfg.DEFAULTS["model"]["think_fallback"] is True
    assert cfg.DEFAULTS["model"]["think_skip_simple"] is True
    for lang in ("en", "es"):
        from pathlib import Path
        data = json.loads((Path(chat_mod.__file__).parent / "web" / "i18n" / f"{lang}.json")
                          .read_text(encoding="utf-8"))
        assert data["setting"]["model__think_fallback"]["label"] and data["setting"]["model__think_skip_simple"]["help"]
