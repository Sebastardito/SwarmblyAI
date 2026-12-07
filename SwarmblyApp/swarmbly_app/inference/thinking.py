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

_SINK: contextvars.ContextVar[Callable[[str], None] | None] = contextvars.ContextVar(
    "swarmbly_thinking_sink", default=None)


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
