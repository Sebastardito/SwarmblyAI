"""Shared fixtures: isolated data dir, app state, fake backend."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Tests never touch the developer's real keychain (3.0.1 keystore).
os.environ["SWARMBLY_KEYRING"] = "off"
# ...nor create projects in the real Documents folder (3.1)
import tempfile  # noqa: E402
os.environ["SWARMBLY_PROJECTS_DIR"] = tempfile.mkdtemp(prefix="swarmbly-projects-")

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swarmbly_app.chat import ChatService  # noqa: E402
from swarmbly_app.db import Database  # noqa: E402
from swarmbly_app.events import EventBus  # noqa: E402
from swarmbly_app.inference.base import GenerationResult  # noqa: E402
from swarmbly_app.state import AppState  # noqa: E402


class AnyGrant:
    """A yes to everything, for tests that drive the scheduler by hand."""

    @staticmethod
    def covers(node_id, message) -> bool:
        return True


class FakeBackend:
    """Deterministic in-memory backend for chat/engine tests."""

    name = "fake"

    def __init__(self, reply: str = "Hello from the fake backend.",
                 delay: float = 0.0, fail: bool = False):
        self.reply = reply
        self.delay = delay
        self.fail = fail
        self.calls: list[dict] = []

    def available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["fake-model:1b"]

    def stream_chat(self, messages, *, model, max_tokens=1024,
                    temperature=0.2, on_delta=None, interrupt=None,
                    system=None, **kw):
        self.calls.append({"messages": messages, "model": model})
        if self.delay:
            import time as _t
            _t.sleep(self.delay)
        if self.fail:
            from swarmbly_app.inference.base import BackendError
            raise BackendError("simulated backend failure")
        if interrupt and interrupt():
            from swarmbly_app.inference.base import Interrupted
            raise Interrupted("interrupted")
        if on_delta:
            for word in self.reply.split(" "):
                on_delta(word + " ")
        return GenerationResult(text=self.reply, model=model,
                                completion_tokens=len(self.reply.split()),
                                total_ms=12)


@pytest.fixture(autouse=True)
def _sending_is_approved(request, monkeypatch):
    """Most tests are about what happens after the person said yes.

    0.10.0b4 asks before any text reaches another computer, and 0.10.0b5
    before any name is looked up. Tests written before them run with those
    questions as they were; the ``real_consent`` mark (``test_consent.py``,
    ``test_supervision.py``) runs with the shipped defaults.
    """
    from swarmbly_app.config import DEFAULTS
    if request.node.get_closest_marker("real_split") is None:
        # 0.11.0: the local model reads each request before it may leave. The
        # fake models of earlier tests answer with prose; ``real_split``
        # (``test_split.py``) runs with the shipped default.
        monkeypatch.setitem(DEFAULTS["swarm"], "understand", False)
    if request.node.get_closest_marker("real_consent") is None:
        monkeypatch.setitem(DEFAULTS["privacy"], "ask_before_sending", False)
        monkeypatch.setitem(DEFAULTS["privacy"], "public_lookup_consent", "personal")
    yield


@pytest.fixture()
def app_state(tmp_path: Path) -> AppState:
    state = AppState(str(tmp_path / "data"))
    # Public evidence is on by default; tests stay off the network unless
    # they turn it on with fake providers.
    state.config.update({"evidence.enabled": False})
    # The claim verifier (3.3) is on by default and adds one short call per
    # labelled sentence after the answer; tests that read the answer's call
    # (fake.calls[-1]) keep it off, and tests/test_verify.py turns it on.
    state.config.update({"compose.verify": False})
    # Reading pages, the paper indexes and the species check go to the
    # network after an approved search; tests that exercise them turn them on.
    state.config.update({"web": {"read_pages": "none", "openalex": False, "europepmc": False,
                                 "species_check": False, "species_query": False,
                                 "js_engine": "off"}})
    yield state
    state.stop()


@pytest.fixture()
def fake_chat(app_state: AppState) -> tuple[ChatService, FakeBackend]:
    fake = FakeBackend()
    app_state.backends.resolve = lambda config=None: fake  # type: ignore[method-assign]
    return app_state.chat, fake


def prepare_guest_for_test(state, timeout: float = 300.0) -> None:
    """Prepare the real sandbox guest cache once for a test that runs it.

    R-005: recipe 5 no longer compiles inside a request, so a test that runs
    the real guest prepares the cache first. The app refuses to start the
    compile below a free-memory floor; CI runners (macOS arm64 has 7 GB in
    all) often report less free memory than that, which says nothing about
    the code under test. The probe is therefore replaced for the test only;
    the floor itself is covered by tests/test_first_launch.py.
    """
    state.sandbox._memory = lambda: 16 * 1024 ** 3
    started = state.sandbox.start()
    assert started.get("started") is True, started
    status = state.sandbox.wait(timeout)
    assert status.get("status") == "ready", status
