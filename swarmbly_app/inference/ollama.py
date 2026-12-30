"""Ollama backend (native streaming /api/chat)."""

from __future__ import annotations

import time
from typing import Any, Callable

import httpx

from .. import egress, test_hosts
from . import thinking
from .base import BackendError, GenerationResult, Interrupted

DEFAULT_URL = "http://127.0.0.1:11434"


def _stream_lines(response: httpx.Response):
    """Ollama returns one JSON object per line."""
    for line in response.iter_lines():
        if line:
            yield line


COLD_LOAD_READ_S = 90.0   # first chunk after a cold model load


# Ollama URL -> (when read, {model: host it forwards to}); a cloud model's
# entry in /api/tags carries "remote_host"
_REMOTE: dict[str, tuple[float, dict[str, str]]] = {}


class OllamaBackend:
    name = "ollama"

    def __init__(self, url: str = DEFAULT_URL, timeout: float = 30.0):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.think: bool | None = None   # Ollama "think": None leaves the model's default
        self.accepts_think = True        # stream_chat(think=…) per call (roles, 3.3)

    def remote_host(self, model: str) -> str:
        """Where Ollama really runs ``model``: "" on this computer, or the host
        it forwards to ("ollama.com" for a cloud model). Read from /api/tags
        ("remote_host", Ollama 0.12 and later), with the name as a fallback."""
        from .. import egress
        now = time.monotonic()
        seen_at, table = _REMOTE.get(self.url, (0.0, {}))
        if now - seen_at > 30:
            try:
                with test_hosts.httpx_client(timeout=3.0) as client:
                    resp = client.get(f"{self.url}/api/tags")
                    resp.raise_for_status()
                    table = {str(m.get("name", "")): egress.host_of(str(m.get("remote_host") or ""))
                             for m in resp.json().get("models", [])}
            except Exception:
                table = {}
            _REMOTE[self.url] = (now, table)
        found = table.get(model) or table.get(f"{model}:latest") or ""
        return found or egress.cloud_host_by_name(model)

    def available(self) -> bool:
        try:
            with test_hosts.httpx_client(timeout=2.0) as client:
                return client.get(f"{self.url}/api/tags").status_code == 200
        except Exception:
            return False

    def list_models(self) -> list[str]:
        try:
            with test_hosts.httpx_client(timeout=3.0) as client:
                resp = client.get(f"{self.url}/api/tags")
                resp.raise_for_status()
                return [m.get("name", "") for m in resp.json().get("models", [])]
        except Exception:
            return []

    def stream_chat(self, messages: list[dict[str, str]], *,
                    model: str, max_tokens: int = 1024,
                    temperature: float = 0.2,
                    on_delta: Callable[[str], None] | None = None,
                    interrupt: Callable[[], bool] | None = None,
                    system: str | None = None,
                    think: bool | None = None,
                    schema: dict[str, Any] | None = None,
                    helper: bool = False,
                    ) -> GenerationResult:
        payload: dict[str, Any] = {
            "model": model,
            "messages": ([{"role": "system", "content": system}] if system else [])
                        + list(messages),
            "stream": True,
            "options": {
                "num_predict": max_tokens,
                "temperature": temperature,
            },
        }
        # The chat's Reasoning switch wins; then the call's own setting (a
        # role, 3.3); then the backend's.  Short helper calls (keywords,
        # checks, table headers) never reason unless asked to: a reasoning
        # model spent thousands of tokens on a 90-token keyword step.
        # ``helper`` says so for a longer one (0.11.0: the split of a request),
        # and ``schema`` makes Ollama write only JSON of that form.
        helper = helper or max_tokens <= 300
        if schema is not None:
            payload["format"] = schema
        if helper:
            think = True if think is True else False
        elif thinking.mode() is not None:
            think = thinking.mode()
        elif think is None:
            think = self.think
        capable = self._model_thinks(model)
        if think is not None and (capable or (thinking.mode() is None and not helper)):
            # the chat's switch is only sent to a model that can reason (Ollama
            # refuses "think" for the others); a role's or the settings' value
            # is sent as before
            payload["think"] = bool(think)
        # A thinking model spends tokens on its reasoning before the answer;
        # with only the answer's budget it could stop before writing anything.
        thinks = think is not False and capable
        if thinks:
            payload["options"]["num_predict"] = max_tokens + thinking.SETTINGS["think_budget"]
        prompt_chars = sum(len(str(m.get("content") or "")) for m in payload["messages"])
        num_ctx, prompt_estimate = thinking.context_size(
            self.url, model, prompt_chars, int(payload["options"]["num_predict"]))
        payload["options"]["num_ctx"] = num_ctx
        # Policy and record at the point where the bytes leave (3.0.1).
        nbytes = len(__import__("json").dumps(payload).encode("utf-8"))
        egress.check_call(self.url, nbytes, reason=f"modelo {model}")
        remote = self.remote_host(model)
        if remote:
            # an Ollama cloud model: the text leaves through the local Ollama,
            # so the policy applies to where it goes, not to 127.0.0.1
            egress.check_call(f"https://{remote}", nbytes, reason=f"modelo {model} (reenviado por Ollama)")
        started = time.monotonic()
        text_parts: list[str] = []
        thought_parts: list[str] = []
        splitter = thinking.ThinkSplitter()
        think_sink = thinking.sink()

        def emit(answer: str, thought: str) -> None:
            if thought:
                thought_parts.append(thought)
                if think_sink:
                    think_sink(thought)
            if answer:
                text_parts.append(answer)
                if on_delta:
                    on_delta(answer)

        prompt_tokens = completion_tokens = load_ns = None
        finish_reason = "stop"
        from .. import progress
        st = progress.step("model.call", model=model, helper=helper, num_ctx=num_ctx,
                           prompt_estimate=prompt_estimate, thinks=bool(thinks))
        phase = {"name": "waiting", "chunks": 0, "last": time.monotonic()}

        def tick(kind: str) -> None:
            phase["chunks"] += 1
            now = time.monotonic()
            if phase["name"] != kind:
                phase["name"] = kind
                st.update(phase=kind, first_ms=int((now - started) * 1000), chunks=phase["chunks"],
                          model=model, helper=helper)
                phase["last"] = now
            elif now - phase["last"] >= 2.0:
                st.update(phase=kind, chunks=phase["chunks"], model=model, helper=helper,
                          elapsed_ms=int((now - started) * 1000))
                phase["last"] = now
        try:
            # The first chunk only arrives once the model is in memory: a cold
            # load took more than 30 s on a Windows node and every such task
            # failed as "timed out" (P3k.1, 23 Oct 2026). Connecting still
            # fails fast; callers stop long generations with ``interrupt``.
            timeout = httpx.Timeout(self.timeout, read=max(self.timeout, COLD_LOAD_READ_S))
            with test_hosts.httpx_client(timeout=timeout) as client:
                with client.stream("POST", f"{self.url}/api/chat", json=payload) as resp:
                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", "replace")[:400]
                        raise BackendError(f"Ollama HTTP {resp.status_code}: {body}")
                    for line in resp.iter_lines():
                        if interrupt and interrupt():
                            raise Interrupted("generation interrupted")
                        if not line:
                            continue
                        try:
                            obj = __import__("json").loads(line)
                        except ValueError:
                            continue
                        message = obj.get("message") or {}
                        if message.get("thinking"):
                            tick("thinking")
                        emit("", message.get("thinking") or "")
                        delta = message.get("content") or ""
                        if delta:
                            tick("writing")
                            emit(*splitter.feed(delta))
                        if obj.get("done"):
                            prompt_tokens = obj.get("prompt_eval_count")
                            completion_tokens = obj.get("eval_count")
                            finish_reason = obj.get("done_reason") or "stop"
                            load_ns = obj.get("load_duration")
                            break
        except httpx.HTTPError as exc:
            st.fail(model=model, error=type(exc).__name__)
            raise BackendError(str(exc)) from exc
        except BaseException as exc:
            st.fail(model=model, error=type(exc).__name__)
            raise
        emit(*splitter.flush())
        elapsed_ms = int((time.monotonic() - started) * 1000)
        answer_text = "".join(text_parts)
        thought_text = "".join(thought_parts)
        if thought_text and not answer_text.strip():
            if thinks and thinking.SWITCHES["fallback"]:
                st.done(model=model, helper=helper, finish=finish_reason, thinking_exhausted=True)
                # T15.2: once more with the reasoning off instead of failing
                # (the reasoning already shown stays in the request's record)
                thinking.note({"kind": "fallback", "model": model, "finish": finish_reason,
                               "thinking_chars": len(thought_text)})
                mode_token = thinking.set_mode(False)
                try:
                    retried = self.stream_chat(messages, model=model, max_tokens=max_tokens,
                                               temperature=temperature, on_delta=on_delta,
                                               interrupt=interrupt, system=system, think=False)
                finally:
                    thinking.reset_mode(mode_token)
                retried.meta = {**(retried.meta or {}), "think_fallback": True,
                                "thinking_chars": len(thought_text)}
                return retried
            # The model reasoned and never answered: say so instead of
            # returning an empty message (an empty answer looked like a hang).
            raise BackendError(f"thinking_exhausted: {finish_reason}")
        gen_s = max(0.001, elapsed_ms / 1000 - (load_ns / 1e9 if isinstance(load_ns, (int, float)) else 0))
        st.done(model=model, helper=helper, tokens=completion_tokens, prompt_tokens=prompt_tokens,
                load_ms=int(load_ns / 1e6) if isinstance(load_ns, (int, float)) else None,
                tok_s=round(completion_tokens / gen_s, 1) if isinstance(completion_tokens, int) else None,
                finish=finish_reason)
        meta_extra: dict[str, Any] = {"num_ctx": num_ctx, "prompt_estimate": prompt_estimate}
        if thought_text:
            meta_extra["thinking_chars"] = len(thought_text)
        if isinstance(prompt_tokens, int) and prompt_tokens >= num_ctx - 32:
            # the prompt filled the window: Ollama dropped part of it
            meta_extra["prompt_truncated"] = True
        return GenerationResult(
            text=answer_text.strip() if thought_text else answer_text, model=model,
            prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
            total_ms=elapsed_ms, finish_reason=finish_reason,
            meta={"backend": self.name, "url": self.url,
                  # time Ollama spent loading the model into memory: a cold
                  # load is not generation speed (P3k, 23 Oct 2026)
                  "load_ms": (int(load_ns / 1e6) if isinstance(load_ns, (int, float))
                              else None), **meta_extra})

    def _model_thinks(self, model: str) -> bool:
        """Whether Ollama reports a ``thinking`` capability for ``model``."""
        from ..node_roles import thinking_capability
        try:
            return thinking_capability(model, {"model": {"backend": "ollama",
                                                         "backend_url": self.url}}) is True
        except Exception:
            return False


# Backwards-friendly helper mirroring the OpenAI-style call shape.
def ollama_chat(url: str, model: str, messages: list[dict[str, str]], **kw: Any) -> GenerationResult:
    return OllamaBackend(url=url).stream_chat(messages, model=model, **kw)
