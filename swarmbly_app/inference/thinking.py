"""Reasoning ("thinking") text from models that think before they answer.

Ollama sends a thinking model's reasoning in ``message.thinking``; older
templates, and other servers, put it inline between ``<think>`` and
``</think>``.  Either way it is not the answer: it must not reach the answer
text, the citations or the checks, and it must not be thrown away either, or a
model that spends its whole budget thinking leaves an empty message.

The chat sets a *sink* for the request it is answering; the backend sends the
reasoning there as it arrives.  Calls made outside an answer (checks, workers)
have no sink and only keep the reasoning in the result's metadata.
"""
from __future__ import annotations

import contextvars
from typing import Callable

# Tokens a thinking model may spend before it starts the answer, on top of the
# answer's own budget.  Without it, num_predict ran out while the model was
# still thinking and no answer was written.
THINK_BUDGET_TOKENS = 6144

# The context window asked of Ollama.  Without num_ctx Ollama uses its own
# default (4096 tokens below 24 GiB of VRAM) and silently drops the start of a
# longer prompt: the system prompt and the instructions went first (a 4573-token
# prompt on 7 Dec 2026).  Settings → Models changes these (model.context_min,
# model.context_max, model.think_budget).
SETTINGS = {"context_min": 8192, "context_max": 32768, "think_budget": THINK_BUDGET_TOKENS}
# T15.2 (golden set, 14 Dec 2026): 20 of 75 answers of qwen3.5:9b spent the
# whole budget reasoning and wrote nothing. With ``model.think_fallback`` the
# call is made once more with the reasoning off instead of failing.
SWITCHES = {"fallback": True}

_SINK: contextvars.ContextVar[Callable[[str], None] | None] = contextvars.ContextVar(
    "swarmbly_thinking_sink", default=None)
# The chat's "Reasoning" switch for this request: None = the model's default
_MODE: contextvars.ContextVar[bool | None] = contextvars.ContextVar("swarmbly_thinking_mode",
                                                                  default=None)


def configure(model_cfg: dict) -> None:
    """Read the context and reasoning budgets from the model settings."""
    def number(key: str, low: int, high: int) -> None:
        try:
            value = int(model_cfg.get(key) or SETTINGS[key])
        except (TypeError, ValueError):
            return
        SETTINGS[key] = max(low, min(high, value))
    number("context_min", 2048, 262144)
    number("context_max", 2048, 262144)
    number("think_budget", 512, 65536)
    SWITCHES["fallback"] = model_cfg.get("think_fallback", True) is not False
    if SETTINGS["context_max"] < SETTINGS["context_min"]:
        SETTINGS["context_max"] = SETTINGS["context_min"]


def set_mode(mode: bool | None) -> contextvars.Token:
    return _MODE.set(mode)


def reset_mode(token: contextvars.Token) -> None:
    _MODE.reset(token)


def mode() -> bool | None:
    return _MODE.get()


_LAST_CTX: dict[tuple[str, str], int] = {}


def context_size(url: str, model: str, prompt_chars: int, num_predict: int) -> tuple[int, int]:
    """The num_ctx for this call and the prompt's estimated tokens.

    Steps of 4096 tokens, never below the last size used for the same model on
    the same server (Ollama reloads a model whenever num_ctx changes), within
    the configured minimum and maximum."""
    estimate = int(prompt_chars / 3.0) + 64
    need = estimate + num_predict + 256
    step = 4096
    size = ((need + step - 1) // step) * step
    size = max(size, SETTINGS["context_min"], _LAST_CTX.get((url, model), 0))
    size = min(size, SETTINGS["context_max"])
    _LAST_CTX[(url, model)] = size
    return size, estimate


# What happened to the reasoning of this request (fallbacks), for its metadata.
_EVENTS: contextvars.ContextVar[list | None] = contextvars.ContextVar(
    "swarmbly_thinking_events", default=None)


def set_events(events: list | None) -> contextvars.Token:
    return _EVENTS.set(events)


def reset_events(token: contextvars.Token) -> None:
    _EVENTS.reset(token)


def note(event: dict) -> None:
    events = _EVENTS.get()
    if events is not None:
        events.append(dict(event))


def set_sink(sink: Callable[[str], None] | None) -> contextvars.Token:
    return _SINK.set(sink)


def reset_sink(token: contextvars.Token) -> None:
    _SINK.reset(token)


def sink() -> Callable[[str], None] | None:
    return _SINK.get()


class ThinkSplitter:
    """Split streamed text into answer and inline ``<think>…</think>`` reasoning.

    Tags may arrive cut across chunks, so a possible partial tag at the end of
    a chunk is held back until the next one decides it.
    """

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self.inside = False
        self._held = ""

    def feed(self, chunk: str) -> tuple[str, str]:
        text = self._held + chunk
        self._held = ""
        answer: list[str] = []
        thought: list[str] = []
        while text:
            tag = self.CLOSE if self.inside else self.OPEN
            at = text.find(tag)
            if at >= 0:
                (thought if self.inside else answer).append(text[:at])
                text = text[at + len(tag):]
                self.inside = not self.inside
                continue
            keep = _partial_suffix(text, tag)
            if keep:
                self._held = text[-keep:]
                text = text[:-keep]
            (thought if self.inside else answer).append(text)
            break
        return "".join(answer), "".join(thought)

    def flush(self) -> tuple[str, str]:
        held, self._held = self._held, ""
        return ("", held) if self.inside else (held, "")


def _partial_suffix(text: str, tag: str) -> int:
    """Length of the longest end of ``text`` that starts ``tag``."""
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if tag.startswith(text[-n:]):
            return n
    return 0


def exhausted_message(lang: str) -> str:
    if str(lang or "").lower().startswith("es"):
        return ("El modelo usó todo su presupuesto razonando y no llegó a escribir la "
                "respuesta. Su razonamiento se muestra arriba. Prueba de nuevo, haz una "
                "pregunta más acotada o elige un modelo sin razonamiento para este paso.")
    return ("The model spent its whole budget reasoning and did not write an answer. "
            "Its reasoning is shown above. Try again, ask a narrower question, or pick "
            "a model without reasoning for this step.")
