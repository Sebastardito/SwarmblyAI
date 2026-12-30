"""v6 defects A6-A9, A11 and A15 (teams, lists, tool schemas, missing rows)."""

from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from swarmbly_app import egress, teams
from swarmbly_app.agent_adapter import AgentAdapter, AgentRun
from swarmbly_app.chat import ChatService, _suspension_reason
from swarmbly_app.engine.orchestrator import Orchestrator, _parse_items
from swarmbly_app.engine.packets import contains_identifier
from swarmbly_app.recipes import ListJob
from swarmbly_app.tools import ToolBroker, ToolCall, ToolDenied, ToolSpec
from swarmbly_app.tools.mcp import _approval_schema, _strict_schema
from swarmbly_app.tools.schema import date_format_warnings

from _v6_material import PRIVATE_GLOSSARY, PUBLIC_A, PUBLIC_B

SHORT = "Explica por qué las abejas ventilan la colmena."
LONG = ("Describe con detalle cómo regulan las abejas obreras la temperatura del "
        "panal durante una ola de calor.")


# -- A6: a team request is not blocked by the complete-request self-check ------------

def _team():
    return next(t for t in teams.builtin_teams() if t["id"] == "example-write-review")


def _leaks(text):
    plan, _roles, _labels = Orchestrator._team_plan(_team(), text)
    return [contains_identifier({"task": {"instruction": t.instruction},
                                 "contract": {}}, "", text) for t in plan.tasks]


def test_a6_short_and_long_requests_pass_the_team_plan():
    assert all(not leak for leak in _leaks(SHORT))
    assert len(LONG) > 80
    assert all(not leak for leak in _leaks(LONG)), _leaks(LONG)


class _Peer:
    def __init__(self, node_id, source="peer"):
        self.node_id = node_id
        self.source = source


class _Directory:
    def __init__(self, remotes, *, circle=True):
        self.local = SimpleNamespace(peer=SimpleNamespace(node_id="local-node"))
        self.remotes = list(remotes)
        self.circle = circle

    def available_workers(self, kind="generate"):
        return [self.local.peer, *self.remotes]

    def classify_peer(self, node_id):
        if not self.circle:
            return {"clase": egress.OWN_NETWORK, "circle_id": "",
                    "circle_name": "", "member_name": ""}
        return {"clase": egress.CIRCLE, "circle_id": "c" * 8,
                "circle_name": "Círculo de prueba", "member_name": "Miembro uno"}


def test_a6_circle_members_admit_the_deliberate_request():
    ok, destinations = Orchestrator._team_circle_destinations(
        _Directory([_Peer("remote-a"), _Peer("remote-b")]))
    assert ok is True
    assert {item["member_name"] for item in destinations} == {"Miembro uno"}


def test_a6_a_peer_outside_the_circle_keeps_the_rule():
    ok, destinations = Orchestrator._team_circle_destinations(
        _Directory([_Peer("remote-a")], circle=False))
    assert ok is False and destinations == []
    plan, _roles, _labels = Orchestrator._team_plan(_team(), LONG)
    message = {"task": {"instruction": plan.tasks[0].instruction}, "contract": {}}
    assert contains_identifier(message, "", LONG, strict_complete=True) == [
        "the complete request"]


def test_a6_the_session_identifier_is_never_waived():
    plan, _roles, _labels = Orchestrator._team_plan(_team(), LONG)
    message = {"task": {"instruction": plan.tasks[0].instruction},
               "contract": {"session_id": "abc123session"}}
    assert contains_identifier(message, "abc123session", "") == ["session identifier"]


def test_a6_the_plan_marks_only_the_request_steps():
    plan, _roles, _labels = Orchestrator._team_plan(_team(), SHORT)
    assert plan.request_steps == {"t0", "t1"}


def test_a6_the_receipt_names_the_circle_and_member(app_state):
    from swarmbly_app.chat import ActiveRequest
    request = ActiveRequest(request_id="r-a6", conversation_id="c1",
                            message_id="m1", mode="lan")
    request.receipt_ctx = {"lane": "PUBLIC"}
    request.ledger = egress.Ledger("r-a6")
    meta = {"executed": "distributed"}
    distributed = {
        "n_tasks": 1,
        "request_sent_to_circle": [{
            "step": "t0", "node": "remote-a", "circle_id": "c" * 8,
            "circle_name": "Círculo de prueba", "member_name": "Miembro uno",
            "request_sent_to_circle": True}],
        "attempts": [{
            "task": "t0", "node": "remote-a", "destination_class": egress.CIRCLE,
            "circle_id": "c" * 8, "circle_name": "Círculo de prueba",
            "member_name": "Miembro uno", "bytes_out": 100, "status": "accepted",
            "executor": "", "passages": 0}],
    }
    ChatService._attach_receipt(app_state.chat, request, meta, "answer",
                                distributed=distributed)
    receipt = meta["receipt"]
    assert receipt["request_sent_to_circle"][0]["member_name"] == "Miembro uno"
    send = next(item for item in receipt["envios"] if item["motivo"].startswith("fragmento"))
    assert send["request_sent_to_circle"] is True
    assert "Círculo de prueba" in send["motivo"]
    assert "Miembro uno" in send["motivo"]


# -- A7: a next line that starts another item is not this item's answer -------------

ITEMS = {1: "K-12", 2: "K-15", 3: "K-17", 4: "K-22"}
REPLY = ("1. K-12\n"
         "K-15. Colmenar Tresmilla\n"
         "2. K-15\n"
         "K-17. Vega Ostrana\n")


def test_a7_next_line_of_another_item_is_not_taken_as_answer():
    parsed = _parse_items(REPLY, ITEMS)
    assert not parsed.get(1, "").startswith("K-15"), parsed
    assert not parsed.get(2, "").startswith("K-17"), parsed


def test_a7_plain_numbered_reply_is_aligned():
    parsed = _parse_items("1. Vega Ostrana\n2. Colmenar Tresmilla\n3. Colmenar Tresmilla\n"
                          "4. No consta", ITEMS)
    assert parsed[1] == "Vega Ostrana" and parsed[2] == "Colmenar Tresmilla"


# -- A8: a list wave kept on this device still carries its passages -----------------

PASSAGE = f"{PRIVATE_GLOSSARY[0]} = {PRIVATE_GLOSSARY[1]} | privado"


class _Orch:
    def run(self, prompt, **kw):
        return {"routed": "local",
                "reason": "privacy tier LOCAL: nothing leaves the device"}


class _ListFake:
    private_material = None

    @staticmethod
    def _glossary_pairs(project_id):
        return []

    def __init__(self):
        self.local_prompts, self.failed = [], []
        self.orchestrator = lambda: _Orch()
        self.bus = SimpleNamespace(publish=lambda *a, **k: None)

    def config(self):
        return {}

    def _list_evidence(self, wave, operation, project_id, source=None):
        return {2: [{"label": "D1 p1", "text": PASSAGE,
                     "source": "glosario_coop.md"}]}

    def _swarm_passage_peers(self, orchestrator):
        return False, set(), "no remote destination is in a circle with circle_passages on"

    def _list_local_wave(self, orchestrator, prompt, local_items, cfg, lang, operation=""):
        self.local_prompts.append(prompt)
        raise RuntimeError("detenido por la prueba tras capturar el prompt")

    def _fail(self, request, message):
        self.failed.append(message)


def test_a8_local_wave_gets_the_documents():
    fake = _ListFake()
    job = ListJob(items=[PUBLIC_A, PRIVATE_GLOSSARY[0], PUBLIC_B],
                  operation=("Para cada elemento indica si es un colmenar público "
                             "o un elemento interno."),
                  where="swarm")
    req = SimpleNamespace(list_job=job, receipt_ctx={}, lang="es",
                          stop_event=threading.Event(), request_id="r1",
                          conversation_id="c1", message_id="m1", project_id="p1")
    ChatService._run_list(fake, req, job.operation)
    assert fake.local_prompts, fake.failed
    assert PASSAGE in fake.local_prompts[0], fake.local_prompts[0]


# -- A9: the model sees the property descriptions and the date format ----------------

SCHEMA = {"type": "object",
          "properties": {"colmenar": {"type": "string"},
                         "mes": {"type": "string", "description": "AAAA-MM",
                                 "pattern": r"^\d{4}-\d{2}$"}},
          "required": ["colmenar", "mes"]}


def test_a9_approval_schema_keeps_the_presentation_fields():
    out = _approval_schema(SCHEMA)
    assert out["properties"]["mes"]["description"] == "AAAA-MM"
    assert out["properties"]["mes"]["pattern"] == r"^\d{4}-\d{2}$"
    strict = _strict_schema(out)
    assert "description" not in strict["properties"]["mes"]
    assert "pattern" not in strict["properties"]["mes"]


def test_a9_date_format_warnings_are_localised():
    warnings = date_format_warnings(_approval_schema(SCHEMA),
                                     {"colmenar": PUBLIC_A, "mes": "Mayo"})
    assert warnings and warnings[0]["format"] == "AAAA-MM"
    assert warnings[0]["message"] == "formato esperado AAAA-MM"
    assert date_format_warnings(_approval_schema(SCHEMA),
                                {"colmenar": PUBLIC_A, "mes": "2026-05"}) == []


def _date_spec() -> ToolSpec:
    model_schema = _approval_schema(SCHEMA)
    strict = _strict_schema(model_schema)
    return ToolSpec("mcp:demo/miel", "mcp_local", "local", strict,
                    "Monthly honey", model_schema=model_schema)


def test_a9_the_broker_refuses_a_value_with_the_wrong_date_format(tmp_path):
    broker = ToolBroker(tmp_path)
    spec = _date_spec()
    calls = []
    broker.register(spec, lambda call, ctx: calls.append(dict(call.arguments)) or "ok")
    broker.approve(spec.id)
    with pytest.raises(ToolDenied, match="AAAA-MM"):
        broker.invoke(ToolCall(spec.id, {"colmenar": PUBLIC_A, "mes": "Mayo"}))
    assert calls == []


def test_a9_the_approval_card_shows_the_expected_format(tmp_path):
    broker = ToolBroker(tmp_path)
    spec = _date_spec()
    broker.register(spec, lambda call, ctx: "ok")
    broker.approve(spec.id)
    adapter = AgentAdapter(broker, lambda: {}, None)
    run = AgentRun(run_id="agent-1", request_id="r1", conversation_id="c1",
                   message_id="m1", project_id="", task="pide la miel de mayo",
                   model="fake:1b", budget={})
    run.state = SimpleNamespace(
        pending=SimpleNamespace(tool=spec.id,
                                arguments={"colmenar": PUBLIC_A, "mes": "Mayo"},
                                why="fixture"),
        pending_reason="", tools=[])
    card = adapter.pending_card(run)
    assert card["format_warnings"][0]["format"] == "AAAA-MM"


def test_a9_the_descriptor_uses_the_presentation_schema(tmp_path, monkeypatch):
    from swarmbly_app import agent_adapter

    broker = ToolBroker(tmp_path)
    spec = _date_spec()
    broker.register(spec, lambda call, ctx: "ok")
    adapter = AgentAdapter(broker, lambda: {}, None)
    seen = {}

    class _Descriptor:
        def __init__(self, **kw):
            seen.update(kw)

    monkeypatch.setattr(agent_adapter, "_runtime",
                        lambda: SimpleNamespace(ToolDescriptor=_Descriptor))
    descriptors = adapter._descriptors("")
    assert descriptors
    assert seen["input_schema"]["properties"]["mes"]["description"] == "AAAA-MM"


# -- A11: an invented tool is not a suspended server --------------------------------

def test_a11_unknown_tool_is_not_described_as_suspended():
    reason = _suspension_reason("unknown tool: publicar_parte", es=True)
    assert "suspend" not in reason
    assert "no existe" in reason and "publicar_parte" in reason
    assert "suspend" not in _suspension_reason(
        "unknown tool: publicar_parte", es=False)


def test_a11_a_tool_that_disappeared_keeps_the_suspension_wording():
    reason = _suspension_reason("unknown tool: mcp:demo/miel", es=True,
                                known_tools={"mcp:demo/miel"})
    assert "suspendió" in reason


# -- A15: "Falta" is missing, not answered ------------------------------------------

def test_a15_missing_markers_are_not_answered():
    res = ChatService._list_swarm_results({}, "1. Vega Ostrana\n2. Falta",
                                          {1: "K-12", 2: "K-22"})
    assert res[1]["status"] == "answered"
    assert res[2]["status"] == "missing"


def test_a15_missing_markers_are_case_and_accent_insensitive():
    for marker in ("Falta.", "NO CONSTA", "Sin información", "No se proporciona información",
                   "No disponible", "Missing", "Not found", "No information"):
        assert ChatService._is_missing_answer(marker), marker
    for answer in ("Vega Ostrana", "No consta en el registro, pero hay 11,8 kg"):
        assert not ChatService._is_missing_answer(answer), answer
