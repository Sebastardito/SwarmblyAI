"""Distributed request orchestrator (composes the SwarmblyAI pipeline).

Algorithms come from ``swarmbly_v0`` (tier classification, router, contract,
plan, typed carries, consensus by multiple alignment, select-then-splice
assembly, entity-grid coherence) and the LCE (lane classifier). This module
adds only what upstream does not contain: plan admission (``admission.py``),
wire packets built from fields (``packets.py``) and asynchronous dispatch
(``scheduler.py``).

Every stage reports an honest status: ``pending → running → completed |
partial | skipped | failed``. Stages that do not apply are *skipped*, never
completed; verification is *partial* (signatures checked, Layer-1
commitments not available) and never presented as complete.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import functools
import re
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import egress, supervision
from ..events import EventBus
from ..inference.base import StreamBackend
from ..p2p.messages import new_session_id
from ..p2p.node import NodeManager
from . import admission as admission_mod
from . import composer, factsheet, understanding
from .consent import (DECLINED, NOT_ASKED, AskToSend, SendDeclined, SendGrant,
                      preview as consent_preview)
from .directory import Directory
from .contract import _TOKENS_PER_WORD, build_contract, requested_words
from .followup import standalone
from .packets import (PacketPlan, build_message, build_search_message,
                      contains_identifier, gamma_for, localise_instruction,
                      measure_rho, minimal_objective)
from .scheduler import (LatencyStats, LevelsOutcome, RunCancelled, Scheduler,
                        TaskFailed, run_levels)

PIPELINE_STAGES = [
    "REQUEST RECEIVED",
    "PRIVACY CLASSIFICATION",
    "ROUTING / DECOMPOSABILITY",
    "TASK PLANNING",
    "PACKET GENERATION",
    "NODE SELECTION",
    "DISPATCHING",
    "MODEL EXECUTION",
    "RESULT RECEPTION",
    "VERIFICATION",
    "CONSENSUS / ALIGNMENT",
    "ASSEMBLY",
    "COHERENCE REPORT",
    "FINAL RESPONSE",
]
DISTRIBUTED_ONLY = PIPELINE_STAGES[3:13]
TIER_ORDER = {"GLOBAL": 0, "TRUSTED": 1, "LOCAL": 2}
# Output budget: tokens asked per task relative to the requested length.
LENGTH_HEADROOM = 1.5
MAX_BUDGET_TOKENS = 8192


class PartsEdited(Exception):
    """The person corrected the parts before saying yes."""

    def __init__(self, proposal: Any, nodes: set[str]):
        super().__init__("the parts were corrected")
        self.proposal, self.nodes = proposal, nodes


class Cancelled(RuntimeError):
    pass


@dataclass
class Stage:
    name: str
    status: str = "pending"
    detail: dict[str, Any] = field(default_factory=dict)
    started: float | None = None
    elapsed_ms: int | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"stage": self.name, "status": self.status}
        out.update(self.detail)
        if self.elapsed_ms is not None:
            out["elapsed_ms"] = self.elapsed_ms
        return out


class StageTracker:
    def __init__(self, bus: EventBus, request_id: str):
        self.bus = bus
        self.request_id = request_id
        self.stages = {name: Stage(name) for name in PIPELINE_STAGES}

    def _emit(self, stage: Stage) -> None:
        self.bus.publish("request.stage", request_id=self.request_id,
                         **stage.to_dict())

    def start(self, name: str, **detail: Any) -> None:
        stage = self.stages[name]
        stage.status, stage.started = "running", time.monotonic()
        stage.detail.update(detail)
        self._emit(stage)

    def _end(self, name: str, status: str, detail: dict[str, Any]) -> None:
        stage = self.stages[name]
        if stage.started is not None:
            stage.elapsed_ms = int((time.monotonic() - stage.started) * 1000)
        stage.status = status
        stage.detail.update(detail)
        self._emit(stage)

    def complete(self, name: str, **detail: Any) -> None:
        self._end(name, "completed", detail)

    def partial(self, name: str, **detail: Any) -> None:
        self._end(name, "partial", detail)

    def skip(self, name: str, reason: str) -> None:
        self._end(name, "skipped", {"reason": reason})

    def fail(self, name: str, detail: str) -> None:
        self._end(name, "failed", {"detail": detail})

    def skip_rest(self, names: list[str], reason: str) -> None:
        for name in names:
            if self.stages[name].status == "pending":
                self.skip(name, reason)

    def list(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.stages.values()]

    def timings(self) -> dict[str, int]:
        return {s.name: s.elapsed_ms for s in self.stages.values()
                if s.elapsed_ms is not None}


class LocalPromptBackend:
    """``generate(prompt)`` on the local model, for transition bridges (SPEC
    §14.3: bridges are generated by the local model). A failing local model
    never aborts assembly: the seam is spliced and the failure recorded."""

    def __init__(self, stream: StreamBackend | None, model: str):
        self._stream = stream
        self.model = model
        self.failures = 0
        self.calls = 0

    def generate(self, prompt: str, **kw: Any) -> str:
        self.calls += 1
        if self._stream is None or not self.model:
            self.failures += 1
            return ""
        try:
            return self._stream.stream_chat(
                [{"role": "user", "content": prompt}], model=self.model,
                max_tokens=int(kw.get("max_tokens", 120)),
                temperature=float(kw.get("temperature", 0.2))).text
        except Exception:
            self.failures += 1
            return ""


class Orchestrator:
    def __init__(self, nodes: NodeManager, bus: EventBus,
                 local_stream: StreamBackend | None,
                 config_getter: Callable[[], dict[str, Any]],
                 local_model: str = "", latency: LatencyStats | None = None,
                 stats_sink: Callable[..., None] | None = None,
                 local_pool_factory: Callable[[], Any] | None = None,
                 speed: Any = None, role_stats: Any = None,
                 public_query: Callable[[str, str], str] | None = None,
                 credits: Any = None,
                 own_pool_factory: Callable[[], Any] | None = None):
        self.nodes = nodes
        # 0.11.0: this computer's chat model as one more worker for the parts.
        self.own_pool_factory = own_pool_factory
        self.bus = bus
        self.local_stream = local_stream
        self.config = config_getter
        self.local_model = local_model
        self.latency = latency or LatencyStats()
        from .scheduler import SpeedStats
        # learned per (node, model); the app keeps one across orchestrator rebuilds
        self.speed = speed or SpeedStats()
        # 3.5, D-018: learned per (node, role), kept the same way.
        from .scheduler import RoleStats
        self.role_stats = role_stats or RoleStats()
        # WP4b: the requester's public-query guard (AppState owns the settings,
        # glossary and private terms). A missing callback falls back to the
        # same guard with no glossary.
        self.public_query = public_query
        self.stats_sink = stats_sink
        self.local_pool_factory = local_pool_factory
        # 3.5, D-020: receipts are issued on acceptance, never before.
        self.credits = credits

    # -- public entry -----------------------------------------------------------
    def run(self, text: str, *, mode: str = "lan", request_id: str | None = None,
            cancel: threading.Event | None = None,
            history: list[dict[str, Any]] | None = None,
            passage_texts: list[str] | None = None,
            passage_peer_ids: set[str] | None = None,
            task_roles: dict[str, str] | None = None,
            team: Any = None,
            project_id: str = "",
            ask_to_send: AskToSend | None = None,
            proposal: Any = None,
            divide: bool | Callable[[Any], bool] = True) -> dict[str, Any]:
        """Execute one request. Returns ``routed`` = distributed | local | error.

        ``proposal`` is an ``Understanding`` the caller already has (the waves
        of a list are read once); otherwise the local model reads the request
        when another computer could receive something. ``divide`` (or its
        answer for what the model read) is false when the reply needs what only
        this computer has, such as the documents of a project: then the request
        is read but not shared out.

        ``ask_to_send`` shows the person the exact packets and returns their
        answer. Without it, and unless ``privacy.ask_before_sending`` is off,
        nothing is sent to another computer (``consent.py``).

        ``history`` is the conversation before ``text`` (role/content dicts).
        It never leaves the device: a follow-up is rewritten locally into a
        self-contained request (``followup.py``), and only that is planned.
        """
        request_id = request_id or uuid.uuid4().hex[:16]
        cfg = self.config()
        swarm_cfg, privacy_cfg = cfg["swarm"], cfg["privacy"]
        tracker = StageTracker(self.bus, request_id)
        started = time.time()

        def local(reason: str, **meta: Any) -> dict[str, Any]:
            tracker.skip_rest(DISTRIBUTED_ONLY, reason)
            tracker.skip("FINAL RESPONSE", "answered by the local model")
            return {"routed": "local", "reason": reason,
                    "metadata": {"routing_decision": reason, **meta},
                    "stages": tracker.list()}

        def declined(exc: SendDeclined, routing: dict[str, Any],
                     router: dict[str, Any]) -> dict[str, Any]:
            for name in PIPELINE_STAGES:
                if tracker.stages[name].status == "running":
                    tracker.skip(name, str(exc))
            # The question listed the public lookups too: a no covers them.
            return local(str(exc), routing={**routing, "remote_allowed": False},
                         router=router, send_consent="declined")

        tracker.start("REQUEST RECEIVED")
        rewritten, rewrite_source = standalone(
            text, history, LocalPromptBackend(self.local_stream, self.local_model))
        if rewritten is None:
            tracker.complete("REQUEST RECEIVED", mode=mode, standalone=rewrite_source)
            tracker.skip_rest(["PRIVACY CLASSIFICATION", "ROUTING / DECOMPOSABILITY"],
                              "follow-up answered with the conversation")
            return local("this message refers to earlier turns and no local model could "
                         "rewrite it as a self-contained request; answered locally with "
                         "the conversation", standalone=rewrite_source)
        rewritten_view = ({"standalone_request": rewritten[:300]}
                          if rewrite_source == "local_rewrite" else {})
        text = rewritten
        tracker.complete("REQUEST RECEIVED", mode=mode, standalone=rewrite_source,
                         **rewritten_view)

        # 1. Privacy: tier (SPEC §15c) and lane (SPEC §15), both on-device.
        tracker.start("PRIVACY CLASSIFICATION")
        decision = self._classify(text, privacy_cfg)
        lane = self._lane(text)
        routing_meta = {"tier": decision["tier"], "swarm_id": None,
                        "classifier": decision["source"], "mtls": False,
                        "lane": lane, "standalone": rewrite_source}
        tracker.complete("PRIVACY CLASSIFICATION", tier=decision["tier"],
                         lane=lane, source=decision["source"],
                         rationale=decision["rationale"],
                         note="automatic triage raises a tier; it never "
                              "certifies the absence of sensitive content")
        # Where may this request go? Remote peers only for GLOBAL + PUBLIC in a
        # swarm mode; the local multi-model pool at any tier (nothing leaves).
        egress_block = ""
        if decision["tier"] == "LOCAL":
            egress_block = "privacy tier LOCAL: nothing leaves the device"
        elif decision["tier"] == "TRUSTED":
            egress_block = ("tier TRUSTED requires mutual TLS (not implemented): "
                            "nothing is sent")
        elif lane == "SENSITIVE":
            egress_block = "content classified SENSITIVE: local execution only (no TEE workers)"
        elif lane == "SANITISABLE":
            egress_block = ("content classified SANITISABLE: pseudonymisation is not "
                            "implemented yet, so it stays local")
        elif mode not in ("lan", "auto"):
            egress_block = f"mode {mode}: no network dispatch"
        pool = self.local_pool_factory() if self.local_pool_factory else None
        read = None
        if not egress_block and mode in ("lan", "auto"):
            # 3.5, WP3 / D-016: a circle relay lets a member that is not on
            # this LAN become visible to placement. Direct paths are still
            # tried first inside ensure_peer; a relay failure is swallowed.
            try:
                self.nodes.ensure_circle_peers()
            except Exception:
                pass
            if self.nodes.available_workers():
                read = proposal if proposal is not None else self.understand(text, cancel)
                if cancel is not None and cancel.is_set():
                    tracker.fail("FINAL RESPONSE", "interrupted by the user")
                    return {"routed": "error", "reason": "interrupted by the user",
                            "metadata": {"routing": routing_meta},
                            "stages": tracker.list(), "status": "stopped"}
                if read is not None:
                    routing_meta["understanding"] = {
                        "decision": read.decision, "parts": len(read.parts),
                        "language": read.language, "problem": read.problem}
                    if read.decision == "personal":
                        egress_block = understanding.PERSONAL
        directory = Directory(self.nodes, pool, remote_allowed=not egress_block,
                              allowed_remote=passage_peer_ids)
        routing_meta["remote_allowed"] = not egress_block
        if passage_peer_ids is not None:
            routing_meta["passage_peer_filter"] = sorted(passage_peer_ids)
        routing_meta["local_pool"] = pool.models if pool else []
        if egress_block and pool is None:
            tracker.skip("ROUTING / DECOMPOSABILITY", egress_block)
            return local(egress_block, routing=routing_meta)

        # 2. A team is an explicit, stored plan: it replaces the router and the
        # planner, never the gates above or below (D-019). The same template
        # therefore runs on one node or several, by role.
        if team is not None:
            tracker.start("ROUTING / DECOMPOSABILITY")
            workers = directory.available_workers()
            adm = admission_mod.Admission(
                True, "team", "stored plan template", text,
                len(team.get("steps") or []))
            tracker.complete("ROUTING / DECOMPOSABILITY",
                             decomposable=False, admission=adm.to_dict(),
                             path=f"team: {team.get('name') or team.get('id') or ''}",
                             remote_allowed=not egress_block,
                             local_pool=len(pool.models) if pool else 0,
                             notes="a stored plan template replaces the router "
                                   "and the planner; privacy, admission, egress, "
                                   "passage and role rules are unchanged")
            router_meta = {"decomposable": False, "team": {
                "id": team.get("id") or "", "name": team.get("name") or "",
                "steps": len(team.get("steps") or [])},
                "admission": adm.to_dict()}
            if not workers:
                return local(egress_block or "no connected worker is available",
                             routing=routing_meta, router=router_meta)
            try:
                return self._distributed(text, adm, decision, lane, routing_meta,
                                         router_meta, directory, tracker, request_id,
                                         started, cancel, mode, False, False,
                                         passage_texts=passage_texts,
                                         task_roles=task_roles, team=team,
                                         project_id=project_id,
                                         ask_to_send=ask_to_send)
            except SendDeclined as exc:
                return declined(exc, routing_meta, router_meta)
            except Cancelled:
                tracker.fail("FINAL RESPONSE", "interrupted by the user")
                return {"routed": "error", "reason": "interrupted by the user",
                        "metadata": {"routing": routing_meta},
                        "stages": tracker.list(), "status": "stopped"}
            except Exception as exc:
                for name in PIPELINE_STAGES:
                    if tracker.stages[name].status == "running":
                        tracker.fail(name, str(exc)[:200])
                tracker.skip_rest(PIPELINE_STAGES, "not reached")
                if tracker.stages["FINAL RESPONSE"].status != "failed":
                    tracker.fail("FINAL RESPONSE", str(exc)[:200])
                return {"routed": "error",
                        "reason": f"team execution failed: {exc}",
                        "metadata": {"routing": routing_meta, "router": router_meta},
                        "stages": tracker.list()}

        # 2. Router + plan admission.
        tracker.start("ROUTING / DECOMPOSABILITY")
        routing = self._route(text)
        workers = directory.available_workers()
        adm = admission_mod.admit(
            text, n_max=int(swarm_cfg.get("n_fragments_max", 4)),
            n_workers=directory.capacity(),
            min_items_per_fragment=int(swarm_cfg.get("min_items_per_fragment", 3)))
        router_override = ""
        if (not routing.decomposable and adm.admitted
                and adm.path == "enumerated"
                and bool(swarm_cfg.get("per_item_batches", True))
                and admission_mod.per_item_operation(text)):
            # 0.10.0b2: the upstream router's cues are English only, so
            # «Para cada uno de los siguientes países…» scored 0.44 against
            # 0.62 and ran locally. An enumerated batch that passed the
            # structural admission (data items, an operation stated first,
            # not one composition) with an explicit per-item operation in any
            # language is fragmentable: each item is answered on its own.
            import dataclasses
            routing = dataclasses.replace(
                routing, decomposable=True,
                rationale=routing.rationale + "; overridden: per-item batch "
                          "admitted structurally (swarm.per_item_batches)")
            router_override = "per_item_batch"
        k_min = max(1, int(swarm_cfg.get("k_min", 1)))
        whole = False
        compose = self._composer_applies(text, adm, swarm_cfg, workers)
        if callable(divide):
            divide = bool(divide(read)) if read is not None else True
        # 0.11.0: a numbered batch keeps its own path (one vote per item) and a
        # long text its outline; for everything else the local model decides.
        batch = routing.decomposable and adm.admitted and adm.path == "enumerated"
        if read is not None and not compose and not batch and workers:
            if read.decision == "split" and divide and read.parts:
                return self._run_parts(
                    text, read, decision, lane, routing_meta, directory, tracker,
                    request_id, started, cancel, mode, ask_to_send, declined)
            if read.decision == "split" and not divide:
                tracker.complete("ROUTING / DECOMPOSABILITY", decomposable=False,
                                 path="whole: it needs documents of this computer",
                                 remote_allowed=not egress_block)
                return local(understanding.OWN_SOURCES, routing=routing_meta,
                             router={"decomposable": False, "by": "own_sources"})
            if read.decision == "whole" and not (pool is not None and k_min >= 2):
                tracker.complete("ROUTING / DECOMPOSABILITY", decomposable=False,
                                 path="whole: decided by the local model",
                                 remote_allowed=not egress_block)
                return local(understanding.WHOLE, routing=routing_meta,
                             router={"decomposable": False, "by": "local_model"})
        if compose:
            pass  # P1: the local model plans sections; workers write them
        elif not (routing.decomposable and adm.admitted) and pool is not None and k_min >= 2:
            # Not fragmentable, but several local families can each answer the
            # whole request and be aligned (SPEC §14b: replicas of one task;
            # nothing is split). Local pool only: the full request never travels.
            whole = True
            directory = Directory(None, pool, remote_allowed=False)
        tracker.complete("ROUTING / DECOMPOSABILITY",
                         decomposable=bool(routing.decomposable),
                         score=round(float(routing.score), 4),
                         threshold=round(float(routing.threshold), 4),
                         threshold_source="swarmbly_v0 default (uncalibrated)",
                         admission=adm.to_dict(),
                         path=("composition: sections planned by the local model"
                               if compose else
                               "whole-request replicas on local models" if whole
                               else "fragments"),
                         remote_allowed=not egress_block,
                         local_pool=len(pool.models) if pool else 0)
        router_meta = {"decomposable": bool(routing.decomposable),
                       "override": router_override,
                       "score": round(float(routing.score), 4),
                       "admission": adm.to_dict(), "whole_request_replicas": whole,
                       "composition": compose}
        if not whole and not compose:
            if not routing.decomposable:
                return local("the router judged the request not decomposable",
                             routing=routing_meta, router=router_meta)
            if not adm.admitted:
                return local(f"not fragmented: {adm.reason}", routing=routing_meta,
                             router=router_meta)
        if not workers:
            return local(egress_block or "no connected worker is available",
                         routing=routing_meta, router=router_meta)

        try:
            return self._distributed(text, adm, decision, lane, routing_meta,
                                     router_meta, directory, tracker, request_id,
                                     started, cancel, mode, whole, compose,
                                     passage_texts=passage_texts,
                                     task_roles=task_roles,
                                     project_id=project_id,
                                     ask_to_send=ask_to_send)
        except SendDeclined as exc:
            return declined(exc, routing_meta, router_meta)
        except Cancelled:
            tracker.fail("FINAL RESPONSE", "interrupted by the user")
            return {"routed": "error", "reason": "interrupted by the user",
                    "metadata": {"routing": routing_meta}, "stages": tracker.list(),
                    "status": "stopped"}
        except Exception as exc:
            for name in PIPELINE_STAGES:
                if tracker.stages[name].status == "running":
                    tracker.fail(name, str(exc)[:200])
            tracker.skip_rest(PIPELINE_STAGES, "not reached")
            if tracker.stages["FINAL RESPONSE"].status != "failed":
                tracker.fail("FINAL RESPONSE", str(exc)[:200])
            return {"routed": "error", "reason": f"distributed execution failed: {exc}",
                    "metadata": {"routing": routing_meta, "router": router_meta},
                    "stages": tracker.list()}

    # -- the parts the local model proposes (0.11.0) ----------------------------------
    def understand(self, text: str, cancel: threading.Event | None = None,
                   parts: bool = True) -> Any:
        """What the local model makes of ``text``; ``None`` when it is not asked.

        ``parts=False`` asks only whether it is personal.
        """
        swarm_cfg = self.config()["swarm"]
        if not swarm_cfg.get("understand", True):
            return None
        model = self._reader_model(str(swarm_cfg.get("understand_model") or ""))
        reader = getattr(self, "_reader", None)
        if reader is None or reader.model != model or reader.stream is not self.local_stream:
            reader = self._reader = understanding.Reader(self.local_stream, model)
        return reader.read(text, cancel, parts)

    def _reader_model(self, chosen: str) -> str:
        key = (chosen, self.local_model, id(self.local_stream))
        if getattr(self, "_reader_for", None) != key:
            import psutil
            self._reader_name = understanding.reader_model(
                chosen, self.local_model, self.local_stream,
                psutil.virtual_memory().total / 1e9)
            self._reader_for = key
        return self._reader_name

    def _run_parts(self, text, proposal, decision, lane, routing_meta, directory, tracker,
                   request_id, started, cancel, mode, ask, declined):
        """Run a split. The person may correct it: what comes back from their
        card is run as they wrote it, without a second question."""
        approved: dict[str, Any] | None = None

        def ask_parts(shown: dict[str, Any]) -> Any:
            if approved is not None and shown.get("kind") != "lookup":
                nodes = {d["id"] for d in shown["destinations"]}
                if (shown["proposal"] == approved["proposal"]
                        and nodes <= approved["nodes"]):
                    return True
            answer = ask(shown)
            if isinstance(answer, dict):
                fixed = understanding.core.edited(
                    proposal, answer.get("parts") or [], answer.get("shared"), text)
                raise PartsEdited(fixed, {d["id"] for d in shown["destinations"]})
            return answer

        while True:
            adm = admission_mod.Admission(True, "parts", "divided by the local model",
                                          text, len(proposal.parts))
            router_meta = {"decomposable": True, "by": "local_model",
                           "edited": approved is not None, "admission": adm.to_dict()}
            tracker.complete("ROUTING / DECOMPOSABILITY", decomposable=True,
                             admission=adm.to_dict(), path="parts: divided by the local model",
                             remote_allowed=directory.remote_allowed)
            try:
                return self._distributed(
                    text, adm, decision, lane, routing_meta, router_meta, directory,
                    tracker, request_id, started, cancel, mode, proposal=proposal,
                    ask_to_send=ask_parts if ask is not None else None)
            except PartsEdited as exc:
                proposal = exc.proposal
                approved = {"proposal": proposal.to_dict(), "nodes": exc.nodes}
            except SendDeclined as exc:
                return declined(exc, routing_meta, router_meta)
            except Cancelled:
                tracker.fail("FINAL RESPONSE", "interrupted by the user")
                return {"routed": "error", "reason": "interrupted by the user",
                        "metadata": {"routing": routing_meta}, "stages": tracker.list(),
                        "status": "stopped"}
            except Exception as exc:
                for name in PIPELINE_STAGES:
                    if tracker.stages[name].status == "running":
                        tracker.fail(name, str(exc)[:200])
                tracker.skip_rest(PIPELINE_STAGES, "not reached")
                if tracker.stages["FINAL RESPONSE"].status != "failed":
                    tracker.fail("FINAL RESPONSE", str(exc)[:200])
                return {"routed": "error", "reason": f"distributed execution failed: {exc}",
                        "metadata": {"routing": routing_meta, "router": router_meta},
                        "stages": tracker.list()}

    # -- the distributed path --------------------------------------------------------
    def _distributed(self, text, adm, decision, lane, routing_meta, router_meta,
                     directory, tracker, request_id, started, cancel, mode, whole=False,
                     compose=False, passage_texts=None, task_roles=None, team=None,
                     project_id="", ask_to_send=None, proposal=None):
        from swarmbly_v0 import planner
        from swarmbly_v0.schema import Plan, Task
        cfg = self.config()
        swarm_cfg = cfg["swarm"]
        workers = directory.available_workers()

        tracker.start("TASK PLANNING")
        path = "composition" if compose else "whole" if whole else adm.path
        # 0.11.0: the contract of a split is read from its parts, never from the
        # request, so nothing the parts leave out can travel in it.
        request = build_contract(
            "\n".join([proposal.shared, *(p.task for p in proposal.parts)]).strip()
            if proposal is not None else
            text if (whole or compose or team is not None) else adm.prompt)
        contract, lang = request.contract, request.lang
        outline = None
        team_labels: dict[str, str] = {}
        team_meta = None
        team_request_steps: set[str] = set()
        if team is not None:
            plan, task_roles, team_labels = self._team_plan(team, text)
            team_request_steps = set(getattr(plan, "request_steps", set()) or set())
            path = "team"
            consumed = {t.task_id: tuple(t.depends_on) for t in plan.tasks}
            levels = _topological_levels(plan)
            team_meta = {"id": team.get("id") or "",
                         "name": team.get("name") or "",
                         "builtin": bool(team.get("builtin")),
                         "steps": len(plan.tasks)}
        elif proposal is not None:
            plan = understanding.core.to_plan(text, proposal)
            consumed = {t.task_id: tuple(t.depends_on) for t in plan.tasks}
            levels = _topological_levels(plan)
        elif compose:
            outline = composer.make_outline(
                text, contract, lang, int(request.target_words or 0),
                LocalPromptBackend(self.local_stream, self.local_model),
                int(swarm_cfg.get("composer_max_sections", 6)))
            plan = Plan(prompt=text, tasks=[
                Task(task_id=f"t{i}",
                     instruction=composer.section_instruction(
                         outline, i, lang,
                         float(swarm_cfg.get("composer_length_factor", 0.8))),
                     kind="section") for i in range(len(outline.sections))])
        elif whole:
            plan = Plan(prompt=text, tasks=[Task(task_id="t0", instruction=text)])
        else:
            # answer_sheet=False: the user's own closing instructions (format,
            # presenter, tables…) travel with every fragment. The upstream
            # answer-sheet mode replaced them with an English "[NN] value"
            # directive (diagnosis 2026-10-15, finding 2).
            plan = planner.plan(adm.prompt, backend=None, n_tasks=adm.n_tasks,
                                contract=contract, force_sequential=False,
                                answer_sheet=False)
            if plan.sequential or len(plan.tasks) < 2:
                raise RuntimeError("the plan is a chain or a single task (SPEC §7)")
        if team is None and proposal is None:
            levels = _topological_levels(plan)
            consumed = {t.task_id: (t.depends_on
                                    if planner.consumes_predecessor(t.instruction)
                                    else ()) for t in plan.tasks}
        tracker.complete("TASK PLANNING", n_tasks=len(plan.tasks),
                         n_levels=len(levels), language=lang,
                         target_words=request.target_words,
                         **({"outline_source": outline.source,
                             "outline_errors": outline.errors,
                             "sections": [s.heading for s in outline.sections]}
                            if outline else {}),
                         **({"team": team_meta} if team_meta else {}),
                         path=("team: stored plan template" if team is not None else
                               "parts: divided by the local model" if proposal is not None else
                               "composition (sections)" if compose else
                               "whole request (replicas)" if whole else adm.path),
                         dispatch_waves=len(_topological_levels_from(consumed)),
                         edges_statement=sum(1 for t in plan.tasks
                                             if t.depends_on and not consumed[t.task_id]))

        tracker.start("PACKET GENERATION")
        session_id = new_session_id()
        positions: dict[str, tuple[int, int]] = {}
        for level_no, level in enumerate(levels):
            for index, task_id in enumerate(sorted(level, key=_order)):
                positions[task_id] = (level_no, index)
        if proposal is not None:
            # Each part once: with two replicas (``k_min`` 2) every part waited
            # for the slowest computer, and the fastest answer won anyway.
            swarm_cfg = {**swarm_cfg, "k_min": 1,
                         "k_max": max(2, int(swarm_cfg.get("k_max", 2)))}
        max_tokens = self._budget(cfg["model"], request, len(plan.tasks),
                                  whole or proposal is not None)
        budgets = {t.task_id: max_tokens for t in plan.tasks}
        if outline is not None:
            rate = _TOKENS_PER_WORD.get(lang, 1.3)
            budgets = {f"t{i}": composer.section_budget(sec, rate)
                       for i, sec in enumerate(outline.sections)}
            max_tokens = max(budgets.values())
        objective = minimal_objective(adm, contract)
        if outline is not None:
            # The request's first sentence states the length of the WHOLE text
            # ("800 words"); a section must not read it as its own target.
            objective = (outline.title or outline.topic or objective)[:240]
        if proposal is not None:
            # What the parts agree on is the only thing said to all of them.
            objective = proposal.shared
        plans: dict[str, PacketPlan] = {}
        gammas: dict[str, dict[str, Any]] = {}
        # A step the requester refuses to send (a search step with no safe
        # public query) fails honestly on its own; it does not abort the plan.
        pre_failed: dict[str, TaskFailed] = {}
        evidence_blocks: dict[str, str] = {}
        for task in plan.tasks:
            level_no, index = positions[task.task_id]
            role = str((task_roles or {}).get(task.task_id)
                       or getattr(task, "role", "") or "")
            instruction = localise_instruction(task.instruction, lang, path)
            if role == "search":
                # WP4b, D-018: a search task carries ONLY a public query: no
                # Γ, no predecessors, no conversation. If the guard cannot
                # produce a query without the requester's private terms,
                # nothing is sent and this step fails honestly.
                instruction = self._public_query_for(task.instruction, project_id)
                if not instruction:
                    pre_failed[task.task_id] = TaskFailed(
                        f"{task.task_id}: role 'search' has no public query "
                        "without private terms; nothing was sent",
                        code="E_PUBLIC_QUERY", reason="policy_refusal")
                    continue
            plans[task.task_id] = PacketPlan(
                task_id=task.task_id, wire_task_id="", level=level_no, index=index,
                instruction=instruction,
                consumes=bool(consumed[task.task_id]),
                depends_on=tuple(task.depends_on), lane=lane,
                role=role)
            gammas[task.task_id] = gamma_for(contract, objective, task.instruction,
                                             self._clamp(budgets[task.task_id], workers),
                                             lang)
            if proposal is not None:
                # «… en un archivo JSON» in a part made every answer come back
                # wrapped in JSON: the part itself says what format it wants.
                gammas[task.task_id]["format"] = "markdown"
        timeout_s = float(swarm_cfg.get("timeout_ms", 60000)) / 1000.0
        temperature = float(cfg["model"].get("temperature", 0.2))

        def make_builder(task_id: str, carries: dict[str, str]):
            def build(attempt: int, family: str | None,
                      model: str | None = None) -> dict[str, Any]:
                if plans[task_id].role == "search":
                    # Only the public query; the scheduler injects the role.
                    return build_search_message(
                        plans[task_id], session_id, attempt,
                        deadline_ms=int(timeout_s * 1000), tier=decision["tier"])
                return build_message(
                    plans[task_id], gammas[task_id], session_id, attempt, carries,
                    positions, max_tokens=self._clamp(budgets[task_id], workers),
                    deadline_ms=int(timeout_s * 1000), tier=decision["tier"],
                    temperature=temperature, model_family=family, model=model)
            return build

        def packets() -> dict[str, dict[str, Any]]:
            return {task.task_id: make_builder(task.task_id, {})(0, None)
                    for task in plan.tasks if task.task_id not in pre_failed}

        # Nothing has left the device up to here, not even a public lookup.
        # The person sees the exact packets first; the public facts found
        # afterwards are the only thing added to them.
        send_consent = self._consent_to_send(
            directory, packets(), plans, cfg, ask_to_send,
            lookup=(self._lookup_plan(plan, path, lane, cfg) if proposal is None else
                    {"names": (factsheet.wanted(proposal) if lane == "PUBLIC" and
                               (cfg.get("evidence") or {}).get("enabled") else []),
                     "topic": ""}), cancel=cancel,
            proposal=proposal,
            # a team's own instructions were not in what the model read
            read="" if team is not None else str(
                (routing_meta.get("understanding") or {}).get("decision") or ""),
            request_text=text)
        if proposal is not None and swarm_cfg.get("own_model_helps", True):
            # After the question on purpose: only the other computers are in it.
            self._join_own_model(directory)
            workers = directory.available_workers()
        sheets: dict[int, Any] = {}
        if proposal is not None:
            evidence_report = {"skipped": "no part names a public subject"}
            if factsheet.wanted(proposal) and (cfg.get("evidence") or {}).get("enabled"):
                if send_consent["lookups"]:
                    sheets, evidence_report = factsheet.gather(
                        proposal, understanding.language_code(proposal.language, lang))
                    evidence_blocks = {f"t{n - 1}": factsheet.block(s)
                                       for n, s in sheets.items()}
                else:
                    evidence_report = {"skipped": "not approved by the person"}
        elif send_consent["lookups"]:
            evidence_blocks, evidence_report = self._evidence(plan, path, lang, lane, cfg)
        else:
            evidence_blocks, evidence_report = {}, {"skipped": "not approved by the person"}
        for task in plan.tasks:
            block = evidence_blocks.get(task.task_id, "")
            if block and task.task_id in plans and plans[task.task_id].role != "search":
                plans[task.task_id].instruction = localise_instruction(
                    _with_block(task.instruction, block), lang, path)
        preview_by_task = packets()
        if send_consent["remote"]:
            directory.grant = SendGrant.of(
                directory.allowed_remote or (),
                [(tid, m, plans[tid].consumes) for tid, m in preview_by_task.items()])
        preview = list(preview_by_task.values())
        rho = measure_rho(preview, text)
        session_hex = contract.session_id
        # A team step whose template carried ``{request}`` is a deliberate
        # send. The ordinary decontextualisation self-check still applies to
        # every other packet; the complete-request rule is waived only when
        # every remote destination is an admitted member of a trusted circle.
        # The session-identifier rule is never waived.
        circle_ok, circle_destinations = (False, [])
        if team_request_steps:
            circle_ok, circle_destinations = self._team_circle_destinations(directory)
        request_sent_steps: set[str] = set()
        for task_id, message in preview_by_task.items():
            deliberate = task_id in team_request_steps and circle_ok
            leaks = contains_identifier(
                message, session_hex,
                "" if deliberate else (text if directory.remote_allowed else ""),
                strict_complete=not deliberate)
            if leaks:  # a refusal, not a warning
                raise RuntimeError("privacy self-check blocked dispatch: packet "
                                   f"would carry {', '.join(leaks)}")
            if deliberate and circle_destinations:
                request_sent_steps.add(task_id)
        tracker.complete("PACKET GENERATION", n_packets=len(preview),
                         send_consent=send_consent["how"],
                         rho_achieved=rho["rho_achieved"], rho_floor=rho["rho_floor"],
                         gamma_chars_max=rho["gamma_chars_max"],
                         max_packet_prompt_fraction=rho["max_packet_prompt_fraction"],
                         max_tokens_per_task=self._clamp(max_tokens, workers),
                         privacy_check=("passed: no session id, no complete request"
                                        if directory.remote_allowed else
                                        "local pool only: nothing leaves the device"),
                         **({"request_sent_to_circle": sorted(request_sent_steps)}
                            if request_sent_steps else {}))

        tracker.start("NODE SELECTION")
        k_min = max(1, int(swarm_cfg.get("k_min", 1)))
        k_max = max(k_min, int(swarm_cfg.get("k_max", k_min + 1)))
        families = sorted({str(m.get("family") or "unknown") for w in workers
                           for m in (w.advertisement.get("models") or [])})
        tracker.complete("NODE SELECTION", workers=len(workers), families=families,
                         local_pool=any(getattr(w, "source", "") == "local" for w in workers),
                         k_min=k_min, k_max=k_max,
                         roles_requested=sorted({p.role for p in plans.values() if p.role}),
                         policy="maximise model-family diversity per task, "
                                "then distinct machines, then lowest load; "
                                "a role task only on a worker advertising it")

        scheduler = Scheduler(
            directory, self.bus, request_id, k_min=k_min, k_max=k_max,
            max_concurrency=int(swarm_cfg.get("max_concurrency", 4)),
            timeout_s=timeout_s,
            hedge_fallback_s=float(swarm_cfg.get("hedge_fallback_ms",
                                                 int(timeout_s * 500))) / 1000.0,
            latency=self.latency,
            min_params_b=float(swarm_cfg.get("min_model_params_b", 1.5)),
            queue_retries=not (self.local_stream is not None and self.local_model),
            speed=self.speed, passage_texts=passage_texts,
            role_stats=self.role_stats, credits=self.credits,
            hedge_max_s=(float(swarm_cfg.get("part_wait_s", 15))
                         if proposal is not None else None))
        carries: dict[str, str] = {}
        resolved: dict[str, dict[str, Any]] = {}
        local_fallbacks: list[str] = []
        local_role_fallbacks: list[dict[str, Any]] = []
        step_provenance: dict[str, dict[str, Any]] = {}
        local_rejected: list[str] = []
        tie_breaks: list[dict[str, Any]] = []
        # Tasks whose result is corpus material: their text may only be
        # forwarded to a destination allowed to receive passages (WP4b).
        sensitive_tasks: set[str] = set()
        tie_break = bool(swarm_cfg.get("tie_break", True))
        embedder, embedder_name = self._embedder()

        async def local_rescue(task_id: str, build, check, reason: str,
                               passages: bool = False):
            """This device's model on the packet, then on the bare task.

            The bare task drops the contract header: on 22 Oct 2026 (P3d.1)
            the same 3B model that translated the whole list correctly echoed
            the Spanish words when the fragment came wrapped in the contract.
            Returns ``(replica, passed_check)``; ``(None, False)`` when there
            is no local model.
            """
            loop = asyncio.get_running_loop()
            message = build(0, None)
            last = None
            for variant in (message, {"task": message.get("task") or {}}):
                replica = await loop.run_in_executor(
                    None, egress.carry(functools.partial(
                        self._local_fallback, task_id, variant,
                        self._clamp(budgets[task_id], []), reason,
                        passages=passages)))
                if replica is None:
                    break
                last = replica
                if check is None or check(replica.text):
                    return replica, True
            if last is not None:
                local_rejected.append(task_id)
            return last, False

        async def run_one(task_id: str):
            if task_id in pre_failed:
                raise pre_failed[task_id]
            build = make_builder(task_id, carries)
            loop = asyncio.get_running_loop()
            check = validators.get(task_id)
            requested_role = plans[task_id].role
            # A search task carries only its public query (no predecessors),
            # so a corpus predecessor is not forwarded by it.
            requires_passages = (requested_role != "search"
                                 and bool(set(consumed[task_id]) & sensitive_tasks))
            try:
                replicas = await scheduler.run_task(task_id, build, budgets[task_id],
                                                    validate=check,
                                                    role=requested_role,
                                                    require_passages=requires_passages)
            except TaskFailed as exc:
                # A search or corpus task has no truthful generic substitute:
                # without its executor the right answer is an honest failure.
                if requested_role and requested_role not in ("large_model", "reasoner"):
                    raise
                # Every remote attempt failed (node gone, deadline, policy).
                # The task is run on this device's model rather than failing
                # the whole answer (P3b.3, 22 Oct 2026: losing the largest
                # node made one section fail and the request with it).
                fallback, ok = await local_rescue(task_id, build, check, str(exc),
                                                  passages=requires_passages)
                if fallback is not None:
                    ran_on = self.local_model or "local model"
                    step_provenance[task_id] = {
                        "kind": "local", "role": requested_role,
                        "ran_on": ran_on, "node": ran_on,
                        "reason": "no role worker answered"}
                    if requested_role:
                        local_role_fallbacks.append(
                            {"task": task_id, "role": requested_role,
                             "node": ran_on, "kind": "local",
                             "ran_on": ran_on,
                             "reason": "no role worker answered"})
                if fallback is None:
                    raise
                if not ok:
                    fallback.telemetry = dict(fallback.telemetry or {}, degraded=True)
                replicas = [fallback]
                local_fallbacks.append(task_id)
            # A generic worker may have answered a role task when no worker
            # advertised the role: the scheduler recorded it on the attempt.
            generic = next((a for a in scheduler.attempts
                            if a.task_id == task_id and a.role_fallback
                            and a.status in ("accepted", "degraded")), None)
            if generic is not None and task_id not in step_provenance:
                step_provenance[task_id] = {
                    "kind": "generic", "role": generic.role,
                    "ran_on": generic.node_id[:12],
                    "node": generic.node_id[:12],
                    "reason": generic.note or "no role worker answered"}
            if check is not None and replicas and all(
                    (r.telemetry or {}).get("degraded") for r in replicas) and not (
                    task_id in local_fallbacks):
                # Every remote replica failed the quality check (e.g. all of
                # them echoed the Spanish words, P3c.1): try this device's
                # model before accepting a degraded answer.
                fallback, ok = await local_rescue(task_id, build, check,
                                                  "all replicas rejected",
                                                  passages=requires_passages)
                if fallback is not None and ok:
                    replicas = [fallback]
                    local_fallbacks.append(task_id)
                    ran_on = self.local_model or "local model"
                    step_provenance[task_id] = {
                        "kind": "local", "role": requested_role,
                        "ran_on": ran_on, "node": ran_on,
                        "reason": "all replicas rejected"}
                    if requested_role:
                        local_role_fallbacks.append(
                            {"task": task_id, "role": requested_role,
                             "node": ran_on, "kind": "local",
                             "ran_on": ran_on,
                             "reason": "all replicas rejected"})
            if path == "enumerated" and tie_break and len(replicas) == 2 and not any(
                    (r.telemetry or {}).get("degraded") for r in replicas):
                items = _item_texts(plan_by_id[task_id].instruction)
                split = _split_items(replicas, items)
                if split:
                    # Two replicas that disagree cannot be decided by a vote;
                    # one more replica on another family breaks the tie, only
                    # on a worker that is free now (P3k.1: a tie-break queued
                    # behind a cold model load added 60 s and then failed)
                    # (P3g.1, 23 Oct 2026: "carro / leite / vermelho" won
                    # over "car / milk / red" as the better-ranked replica).
                    try:
                        extra = await scheduler.run_task(
                            task_id, build, budgets[task_id], validate=check,
                            k_min=1, k_max=1, start_number=len(scheduler.attempts),
                            reason="tie_break", free_only=True,
                            exclude={(r.node_id, r.family) for r in replicas},
                            role=plans[task_id].role,
                            require_passages=requires_passages)
                    except TaskFailed:
                        extra = []
                    extra = [r for r in extra if not (r.telemetry or {}).get("degraded")]
                    if extra:
                        replicas = replicas + extra[:1]
                        tie_breaks.append({"task": task_id, "items": split})
            outcome = await loop.run_in_executor(
                None, egress.carry(functools.partial(
                    self._resolve, task_id, replicas, contract, embedder,
                    policy="items" if path == "enumerated" else "whole",
                    lang=lang, budget=self._clamp(budgets[task_id], workers),
                    items=(_item_texts(plan_by_id[task_id].instruction)
                           if path == "enumerated" else None),
                    required=required_by_task.get(task_id),
                    critical=critical_by_task.get(task_id),
                    target_words=(outline.sections[_order(task_id)].words
                                  if outline is not None
                                  and outline.sections[_order(task_id)].kind != "table"
                                  else None))))
            resolved[task_id] = outcome
            # A step that read document material may repeat it, so its own
            # result counts as document material for the steps after it.
            if requires_passages or any(rep.executor == "corpus" for rep in replicas):
                sensitive_tasks.add(task_id)
            carries[task_id] = (
                understanding.carry(outcome["text"], max(
                    [len(d) for d in consumed.values() if task_id in d] or [1]))
                if proposal is not None else
                planner.summarize_fragment(outcome["text"], typed=True))
            return outcome

        plan_by_id = {t.task_id: t for t in plan.tasks}
        validators = (self._validators(plan, path, outline) if proposal is None else {
            f"t{i}": understanding.FilesCheck(proposal, i + 1)
            for i in range(len(proposal.parts))
            if understanding.core.missing_files(proposal, i + 1, "")})
        required_by_task = ({f"t{i}": [k for req in sec.must_include
                                       for k in composer.requirement_keys(req)]
                             for i, sec in enumerate(outline.sections) if sec.kind != "table"}
                            if outline is not None else {})
        critical_by_task = ({f"t{i}": [k for req in sec.must_include
                                       for k in composer.proper_keys(req)]
                             for i, sec in enumerate(outline.sections) if sec.kind != "table"}
                            if outline is not None else {})
        order = [t.task_id for t in sorted(plan.tasks, key=lambda t: positions[t.task_id])]
        for name in ("DISPATCHING", "MODEL EXECUTION", "RESULT RECEPTION"):
            tracker.start(name)
        outcome = LevelsOutcome()
        # Twelve parts on two computers take six turns, not one (0.11.0).
        slots = max(1, min(int(swarm_cfg.get("max_concurrency", 4)), directory.capacity()))
        turns = (sum(-(-len(level) // slots) for level in _topological_levels_from(consumed))
                 if proposal is not None else len(levels))
        deadline = time.monotonic() + timeout_s * max(2, k_max) * turns + 30
        future = asyncio.run_coroutine_threadsafe(
            run_levels(scheduler, order, consumed, run_one, outcome=outcome,
                       deadline=deadline, cancel=cancel), self._loop())
        while True:
            try:
                future.result(timeout=0.2)
                break
            except RunCancelled:
                raise Cancelled()
            except concurrent.futures.TimeoutError:
                pass
            if cancel is not None and cancel.is_set():
                future.cancel()
                raise Cancelled()
            if time.monotonic() > deadline + 5:
                future.cancel()
                raise RuntimeError("distributed execution exceeded its global deadline")

        # Only a step whose state says completed may enter assembly. This
        # also covers a global deadline that cancelled a task after it had
        # already written its side-effect result.
        resolved = {task_id: value for task_id, value in resolved.items()
                    if outcome.state(task_id).status == "completed"}
        # D-019: what completed, what did not and why. A step that was never
        # run because a predecessor failed says which step blocked it.
        steps_meta: list[dict[str, Any]] = []
        for task_id in order:
            state = outcome.state(task_id)
            task = plan_by_id[task_id]
            step_meta = {
                "step": task_id,
                "name": team_labels.get(task_id) or _task_label(task),
                "role": str((task_roles or {}).get(task_id)
                            or getattr(task, "role", "") or ""),
                **state.to_dict()}
            provenance = step_provenance.get(task_id)
            if provenance:
                # The step ran on a fallback; the answer may be complete, but
                # the metadata never pretends the role worker answered it.
                step_meta.update({
                    "role_fallback": True,
                    "ran_on": provenance.get("ran_on", ""),
                    "fallback": dict(provenance),
                })
                if state.status == "completed" and not step_meta.get("detail"):
                    step_meta["detail"] = (f"ran on {provenance.get('ran_on', '')} "
                                           f"(role unavailable)")
            steps_meta.append(step_meta)
        completed_steps = [s for s in steps_meta if s["status"] == "completed"]
        missing_steps = [s for s in steps_meta if s["status"] != "completed"]
        if not completed_steps:
            answer_status = "failed"
        elif missing_steps:
            answer_status = "partial"
        else:
            answer_status = "complete"

        attempts = [a.to_dict() for a in scheduler.attempts]
        # A team request that actually reached a CIRCLE member is reported by
        # step and destination, in the run metadata and (see chat) the receipt.
        circle_request_sends: list[dict[str, Any]] = []
        seen_circle_sends: set[tuple[str, str, str]] = set()
        for attempt in attempts:
            if attempt.get("task") not in request_sent_steps:
                continue
            circle_name = str(attempt.get("circle_name") or "")
            member_name = str(attempt.get("member_name") or "")
            if not (circle_name or member_name):
                continue
            key = (str(attempt.get("task") or ""), circle_name, member_name)
            if key in seen_circle_sends:
                continue
            seen_circle_sends.add(key)
            circle_request_sends.append({
                "step": str(attempt.get("task") or ""),
                "node": str(attempt.get("node") or ""),
                "circle_id": str(attempt.get("circle_id") or ""),
                "circle_name": circle_name,
                "member_name": member_name,
                "request_sent_to_circle": True,
            })
        accepted = [a for a in scheduler.attempts if a.status in ("accepted", "degraded")]
        failed = [a for a in scheduler.attempts if a.status == "failed"]
        role_fallbacks = [
            {"task": a["task"], "role": a["role"], "node": a["node"],
             "kind": "generic", "ran_on": a["node"],
             "reason": a.get("note") or "no role worker answered"}
            for a in attempts if a.get("role_fallback")] + local_role_fallbacks
        role_failed = [
            {"task": a.task_id, "role": a.role, "node": a.node_id[:12],
             "code": a.code}
            for a in failed if a.role]
        if role_fallbacks:
            routing_meta["role_unavailable"] = role_fallbacks
        tracker.complete("DISPATCHING", attempts=len(attempts), hedges=scheduler.hedges,
                         retries=scheduler.retries, rejected_quality=scheduler.rejected,
                         role_fallbacks=role_fallbacks, role_failed=role_failed,
                         missing_steps=[{"step": s["step"], "reason": s.get("reason", "")}
                                        for s in missing_steps],
                         hedge_timer=",".join(sorted(scheduler.hedge_timer_source)))
        tracker.complete("MODEL EXECUTION",
                         gen_ms_total=sum(int((a.get("telemetry") or {}).get("gen_ms") or 0)
                                          for r in resolved.values()
                                          for a in r["replica_meta"]),
                         tokens_out=sum(int(a.tokens_out or 0) for a in accepted))
        tracker.complete("RESULT RECEPTION", accepted=len(accepted), failed=len(failed),
                         timeouts=scheduler.timeouts)

        signature_failures = sum(1 for a in scheduler.attempts if a.code == "E_VERIFY_FAILED")
        schema_failures = sum(1 for a in scheduler.attempts if a.code == "E_SCHEMA")
        tracker.start("VERIFICATION")
        tracker.partial("VERIFICATION", signatures_checked=len(accepted) + signature_failures,
                        signature_failures=signature_failures,
                        schema_failures=schema_failures,
                        layer1_commitment="not available (SPEC §21.1: no normative "
                                          "construction) — not simulated",
                        sampled_audit="not available")

        multi = {tid: r for tid, r in resolved.items() if r["consensus"] is not None}
        if multi:
            tracker.start("CONSENSUS / ALIGNMENT")
            tracker.complete("CONSENSUS / ALIGNMENT", tasks=len(multi),
                             policy=("item vote (majority per numbered item); "
                                     "per-unit alignment reported as divergence"
                                     if path == "enumerated" else
                                     "whole-replica selection; per-unit alignment "
                                     "reported as divergence only"),
                             mean_agreement=round(sum(r["consensus"]["mean_agreement"]
                                                      for r in multi.values()) / len(multi), 4),
                             thresholds="placeholder α (uncalibrated)",
                             caveat="agreement is convergence, not correctness; "
                                    "cross-family errors are correlated (L23)")
            waived = None
        else:
            waived = ("k_min=1_requested" if k_min == 1
                      else "insufficient_distinct_node_family_pairs")
            tracker.skip("CONSENSUS / ALIGNMENT", waived)

        tracker.start("ASSEMBLY")
        role_sources = self._role_sources(resolved)
        bridge_backend = LocalPromptBackend(self.local_stream, self.local_model)
        if any(source.get("kind") == "corpus" for source in role_sources) \
                and not self._local_model_passages_allowed():
            # Corpus material is the requester's passage material. If this
            # device's model is a third-party service without
            # privacy.third_party_passages, no bridge text may be generated
            # from it; the fragments are spliced without a bridge.
            bridge_backend = LocalPromptBackend(None, "")
        final_meta = None
        if proposal is not None:
            for value in resolved.values():
                value["text"] = understanding.unwrap(value["text"])
            texts, final_meta = understanding.final_answer(
                text, [(p.task, resolved[f"t{i}"]["text"])
                       for i, p in enumerate(proposal.parts) if f"t{i}" in resolved],
                [line for s in sheets.values() for line in
                 (f"{s.title} — {x} [Wikidata]" for x in s.lines())],
                [proposal.parts[_order(s["step"])].task for s in missing_steps],
                proposal.language, self.local_stream,
                self._reader_model(str(swarm_cfg.get("understand_model") or "")),
                MAX_BUDGET_TOKENS,
                cancel) if resolved else ("", {"by": "none", "why": "no part came back"})
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            seams, seam_policy = [], ("one answer written by this computer's model"
                                      if final_meta["by"] == "local_model"
                                      else f"parts joined: {final_meta['why']}")
        elif outline is not None:
            texts, seams, seam_policy = self._assemble_composition(
                plan, outline, resolved, embedder)
        else:
            texts, seams, seam_policy = self._assemble(plan, contract, resolved,
                                                       bridge_backend, embedder, adm.path)
        tracker.complete("ASSEMBLY", n_seams=len(seams), seam_policy=seam_policy,
                         bridges=sum(1 for s in seams if s["path"] == "bridge"),
                         bridge_failures=bridge_backend.failures,
                         embedder=embedder_name)

        truncated = sorted(tid for tid, r in resolved.items() if r.get("truncated"))

        tracker.start("COHERENCE REPORT")
        coherence = self._coherence(texts, seams, embedder_name)
        tracker.complete("COHERENCE REPORT", **{k: v for k, v in coherence.items()
                                                if k != "errors"})
        # D-019: a partial answer names every step that could not be completed
        # and why. A list keeps its per-item statuses and is rebuilt by the
        # recipe; adding prose there would corrupt the table.
        partial_note = ""
        if missing_steps:
            partial_note = _missing_note(lang, missing_steps)
            if answer_status == "partial" and path != "enumerated" and texts:
                texts = texts.rstrip() + "\n\n" + partial_note

        participants = {}
        for a in accepted:
            is_local = getattr(directory.peers.get(a.node_id), "source", "") == "local"
            participants.setdefault((a.node_id, a.model), {
                "node": a.node_id[:12], "family": a.family, "version": a.model,
                "role": "local model" if is_local else "worker", "tasks": 0})
            participants[(a.node_id, a.model)]["tasks"] += 1
        p_observed = (len(failed) / len(attempts)) if attempts else 0.0
        c = (len(attempts) / len(plan.tasks)) if plan.tasks else 0.0
        total_ms = int((time.time() - started) * 1000)
        consensus_meta = None
        if multi:
            consensus_meta = {
                "k_min": k_min, "k_max": k_max,
                "families": sorted({f for r in multi.values()
                                    for f in r["consensus"]["families"]}),
                "mean_agreement": round(sum(r["consensus"]["mean_agreement"]
                                            for r in multi.values()) / len(multi), 4),
                "per_task": {tid: r["consensus"] for tid, r in multi.items()},
                "policy": ("item_vote" if path == "enumerated" else "whole_replica"),
                "alpha_high": multi[next(iter(multi))]["consensus"]["alpha_high"],
                "alpha_low": multi[next(iter(multi))]["consensus"]["alpha_low"],
                "thresholds_source": "swarmbly_v0 provisional defaults (uncalibrated)",
                "interpretation": "agreement, not accuracy (SPEC §14b.6, L13, L23)",
            }
        metadata = {
            **{k: rho[k] for k in ("rho_achieved", "rho_target", "rho_floor",
                                   "rho_reachable", "rho_policy")},
            # 3.5, D-019: complete | partial | failed, and the state of every
            # step (completed, failed with a reason, or blocked by a step).
            "status": answer_status,
            "steps": steps_meta,
            "missing_steps": missing_steps,
            "partial_note": partial_note,
            "team": team_meta,
            **({"shared": proposal.shared, "final": final_meta,
                "parts": self._parts_report(proposal, resolved, steps_meta, directory, sheets)}
               if proposal is not None else {}),
            **({"request_sent_to_circle": circle_request_sends}
               if circle_request_sends else {}),
            "n_tasks": len(plan.tasks), "n_levels": len(levels),
            "language": lang,
            "length": {"target_words": request.target_words,
                       "explicit": request.length_explicit,
                       "max_tokens_per_task": self._clamp(max_tokens, workers)},
            "truncated_tasks": truncated,
            "composition": ({"outline": outline.to_dict(),
                             "requirements": composer.requirement_report(outline, texts),
                             "target_words": request.target_words}
                            if outline is not None else None),
            "max_packet_prompt_fraction": rho["max_packet_prompt_fraction"],
            "tau_sem": self._tau_sem(), "tau_source": self._tau_source(embedder_name),
            "seams": seams,
            "coherence": coherence,
            "verification": {"commitments_checked": 0, "failures": signature_failures,
                             "audited": 0, "signatures_checked":
                             len(accepted) + signature_failures,
                             "commitment": "not_available"},
            "consensus": consensus_meta,
            "consensus_waived_reason": waived,
            "coverage": {"c": round(c, 3), "p_observed": round(p_observed, 3),
                         "c_eff": round(c * (1 - p_observed), 3),
                         "expected_uncovered_fraction": round(p_observed ** max(c, 1), 4),
                         "source": "measured attempts of this request (estimate)"},
            "routing": routing_meta,
            "nodes": list(participants.values()),
            "router": router_meta,
            "attempts": attempts,
            "hedges": scheduler.hedges, "retries": scheduler.retries,
            "rejected_quality": scheduler.rejected,
            "local_fallback_tasks": sorted(local_fallbacks),
            "local_fallback_rejected": sorted(set(local_rejected)),
            # 3.5, D-018: requested roles, honest substitutions and what this
            # requester observed per (node, role). Never the peer's own claim.
            "role_fallbacks": role_fallbacks,
            "step_fallbacks": [dict(step_provenance[t], task=t)
                               for t in order if t in step_provenance],
            "role_failed": role_failed,
            "role_outcomes": (scheduler.role_stats.snapshot()
                              if any(a.get("role") for a in attempts) else []),
            # WP4b: material returned by the search/corpus executors, with the
            # circle and member the requester sent to. Corpus entries are
            # third-party passages, never the requester's own sources.
            "role_sources": role_sources,
            "evidence": evidence_report,
            "tie_breaks": tie_breaks,
            "timeouts": scheduler.timeouts,
            "bytes": {"out": sum(a["bytes_out"] for a in attempts),
                      "in": sum(a["bytes_in"] for a in attempts)},
            "stage_ms": tracker.timings(),
            "total_ms": total_ms,
            "embedder": embedder_name,
            "seam_policy": seam_policy,
            "mode": mode,
            "spec": "SwarmblyAI SPEC v0.2 (rev. 2); app extensions documented",
        }
        if self.stats_sink is not None:
            try:
                self.stats_sink(dispatched=len(attempts), dispatch_failed=len(failed),
                                distributed_requests=1)
            except Exception:
                pass
        tracker.start("FINAL RESPONSE")
        tracker.complete("FINAL RESPONSE", total_ms=total_ms)
        return {"routed": "distributed", "text": texts, "metadata": metadata,
                "status": answer_status, "stages": tracker.list()}

    # -- pieces ---------------------------------------------------------------------
    def _join_own_model(self, directory: Any) -> None:
        """Let this computer's model take parts too, when it is not already in."""
        if directory.local is not None or self.own_pool_factory is None:
            return
        try:
            pool = self.own_pool_factory()
        except Exception:
            return
        if pool is not None:
            directory.add_local(pool)

    @staticmethod
    def _parts_report(proposal, resolved, steps_meta, directory,
                      sheets) -> list[dict[str, Any]]:
        """Each part, who worked on it and what came back."""
        state = {s["step"]: s for s in steps_meta}
        local_id = directory.local.peer.node_id[:12] if directory.local is not None else ""
        out = []
        for number, part in enumerate(proposal.parts, 1):
            got = resolved.get(f"t{number - 1}") or {}
            meta = (got.get("replica_meta") or [{}])[0]
            step = state.get(f"t{number - 1}") or {}
            node = str(meta.get("node") or "")
            text = str(got.get("text") or "")
            out.append({"part": number, "task": part.task, "needs": list(part.needs),
                        "reads": list(understanding.core.receives(proposal, number)),
                        "gives": part.gives,
                        "source": sheets[number].to_dict() if number in sheets else None,
                        "unlinked": (list(understanding.core.missing_files(
                            proposal, number, text)) if text else []),
                        "status": step.get("status", ""), "reason": step.get("reason", ""),
                        "node": node, "model": str(meta.get("model") or ""),
                        "here": bool(node and node == local_id) or bool(step.get("fallback")),
                        "member": str(meta.get("member_name") or ""),
                        "circle": str(meta.get("circle_name") or ""),
                        "text": text})
        return out

    @staticmethod
    def _team_circle_destinations(directory: Any) -> tuple[bool, list[dict[str, str]]]:
        """Whether every remote destination is an admitted CIRCLE member.

        A team step that embeds ``{request}`` sends the request on purpose.
        That is admissible only while every worker the packet could reach is
        a member of a trusted circle; one peer outside every circle keeps the
        ordinary privacy self-check in force.
        """
        local_id = ""
        local = getattr(directory, "local", None)
        if local is not None:
            local_id = str(getattr(getattr(local, "peer", None), "node_id", "") or "")
        try:
            workers = list(directory.available_workers())
        except Exception:
            return False, []
        remote = [worker for worker in workers
                  if str(getattr(worker, "node_id", "") or "") != local_id
                  and str(getattr(worker, "source", "") or "") != "local"]
        destinations: list[dict[str, str]] = []
        for worker in remote:
            node_id = str(getattr(worker, "node_id", "") or "")
            try:
                destination = directory.classify_peer(node_id)
            except Exception:
                return False, []
            if str(destination.get("clase") or "") != egress.CIRCLE:
                return False, []
            destinations.append({
                "node": node_id[:12],
                "circle_id": str(destination.get("circle_id") or ""),
                "circle_name": str(destination.get("circle_name") or ""),
                "member_name": str(destination.get("member_name") or ""),
            })
        return True, destinations

    @staticmethod
    def _team_plan(team: Any, text: str):
        """A stored team as an ordinary plan: substitution, deps and roles.

        Dependencies are data edges here (not guessed from the instruction):
        a team says which earlier step it consumes, so the same template is
        dispatched the same way on one node or several. ``{request}`` is the
        user's request, substituted into the step templates.
        """
        from swarmbly_v0.schema import Plan, Task
        steps = list((team or {}).get("steps") or [])
        index: dict[str, int] = {}
        tasks: list[Task] = []
        roles: dict[str, str] = {}
        labels: dict[str, str] = {}
        request_steps: set[str] = set()
        for number, step in enumerate(steps):
            step_id = str(step.get("id") or f"s{number + 1}")
            depends = []
            for dep in step.get("depends_on") or []:
                dep = str(dep)
                if dep not in index:
                    raise ValueError(
                        f"team step {step_id!r} depends on {dep!r}, which is "
                        "not an earlier step")
                depends.append(f"t{index[dep]}")
            task_id = f"t{number}"
            template = str(step.get("instruction") or "")
            instruction = template.replace("{request}", text)
            if "{request}" in template:
                # A deliberate send of the request, not a decontextualised
                # fragment. Only a team step carries this mark; the ordinary
                # swarm self-check does not look at it.
                request_steps.add(task_id)
            tasks.append(Task(task_id=task_id, instruction=instruction,
                              depends_on=tuple(depends)))
            roles[task_id] = str(step.get("role") or "")
            labels[task_id] = str(step.get("name") or task_id)
            index[step_id] = number
        if not tasks:
            raise ValueError("a team needs at least one step")
        plan = Plan(prompt=text, tasks=tasks)
        # Kept on the plan so the 3-tuple contract of this helper (and its
        # callers) does not change; the packet stage reads it.
        plan.request_steps = request_steps
        return plan, roles, labels

    def _resolve(self, task_id, replicas, contract, embedder, *, policy: str = "units",
                 lang: str | None = None, budget: int | None = None,
                 items: dict[int, str] | None = None,
                 required: list[str] | None = None,
                 target_words: int | None = None,
                 critical: list[str] | None = None) -> dict[str, Any]:
        """One text per task: the only replica, or a consensus over replicas (§14b).

        ``policy="units"`` (independent items of a batch) returns upstream's
        per-unit consensus text. ``policy="whole"`` (a composition, a whole
        request) selects ONE complete replica: upstream per-unit consensus
        picks a medoid per unit, which on two different essays produced a
        patchwork of both, in two languages (diagnosis 2026-10-15, finding 5).
        The per-unit alignment is still computed and reported as divergence.

        ``policy="items"`` (an enumerated batch) votes per numbered item: each
        replica's answer to item *n* is parsed, the majority value wins, ties
        go to the best-ranked replica (as in ``"whole"``). Per-unit alignment
        on short answer sheets appended a second replica's re-listed items to
        the first (live smoke test 2026-10-16). When fewer than half the items
        can be parsed, the policy falls back to ``"whole"``.
        """
        meta = [{"node": r.node_id[:12], "family": r.family, "model": r.model,
                 "elapsed_ms": r.elapsed_ms, "telemetry": r.telemetry,
                 "truncated": _is_truncated(r, budget),
                 "sources": r.sources, "executor": r.executor,
                 "circle_id": r.circle_id, "circle_name": r.circle_name,
                 "member_name": r.member_name}
                for r in replicas]
        if len(replicas) < 2:
            text = replicas[0].text
            if policy == "items" and items:
                text = _normalise_items(text, items, lang,
                                        bool((replicas[0].telemetry or {}).get("degraded")))
            return {"text": text, "consensus": None, "replica_meta": meta,
                    "truncated": meta[0]["truncated"]}
        from swarmbly_v0.consensus import Replica as UpReplica, consensus
        result = consensus([UpReplica(replica_id=f"r{i}", text=r.text, family=r.family,
                                      model=r.model) for i, r in enumerate(replicas)],
                           contract, embedder)
        block = {
            "k": result.k, "families": list(result.families),
            "mean_agreement": round(float(result.mean_agreement), 4),
            "units": [{"label": u.label, "agreement": round(float(u.agreement), 4),
                       "text": u.text[:160]} for u in result.units],
            "low_confidence_regions": [
                {"start": r.start, "end": r.end,
                 "mean_agreement": round(float(r.mean_agreement), 4),
                 "text": r.text[:200]} for r in result.low_confidence_regions],
            "alpha_high": result.alpha_high, "alpha_low": result.alpha_low,
        }
        if policy == "units":
            return {"text": result.text or replicas[0].text, "consensus": block,
                    "replica_meta": meta,
                    "truncated": all(m["truncated"] for m in meta)}
        chosen, selection = _select_whole(replicas, meta, embedder, lang, required,
                                          target_words, critical)
        if policy == "items" and items:
            vote = _vote_items(replicas, items, selection["ranking"], lang)
            if vote is not None:
                text, report = vote
                block["selection"] = report
                return {"text": text, "consensus": block, "replica_meta": meta,
                        "truncated": False}
        block["selection"] = selection
        text = replicas[chosen].text
        if policy == "items" and items:
            text = _normalise_items(text, items, lang, bool(
                (replicas[chosen].telemetry or {}).get("degraded")))
        return {"text": text, "consensus": block, "replica_meta": meta,
                "truncated": meta[chosen]["truncated"]}

    def _assemble(self, plan, contract, resolved, bridge_backend, embedder, path):
        """Select-then-splice (SPEC §14). For an enumerated batch the items
        are independent by construction: junctions are spliced, never bridged
        (a transition sentence between list items only adds noise); seam
        similarities are still measured and reported."""
        from swarmbly_v0.assembler import fragments_from_mapping, select_then_splice
        mapping = {t.task_id: [resolved[t.task_id]["text"]] for t in plan.tasks
                   if t.task_id in resolved}
        fragments = fragments_from_mapping(mapping, plan=plan)
        if path == "enumerated":
            tau, join, policy = -2.0, True, "list: independent items, spliced (no bridges)"
        else:
            tau, join, policy = self._tau_sem(), False, "τ_sem: bridge below threshold"
        assembly = select_then_splice(fragments, contract, bridge_backend, tau,
                                      plan=plan, embedder=embedder,
                                      paragraph_join=join)
        seams = [{"left": s.left_task, "right": s.right_task,
                  "similarity": round(float(s.similarity), 4),
                  "path": "bridge" if s.bridged else "splice"}
                 for s in assembly.seams]
        if path == "enumerated":
            # One answer per line, in item order. The upstream splice adds a
            # period at each fragment's end ("4. Reptil."), which changes the
            # answer itself; the seams above are still its measurement.
            ordered = sorted((t for t in plan.tasks if t.task_id in resolved),
                             key=lambda t: _order(t.task_id))
            text = "\n".join(resolved[t.task_id]["text"].strip() for t in ordered)
            return text, seams, policy
        return assembly.text, seams, policy

    def _consent_to_send(self, directory, packets: dict[str, dict[str, Any]],
                         plans: dict[str, PacketPlan], cfg: dict[str, Any],
                         ask: AskToSend | None, *, lookup: dict[str, Any],
                         cancel: threading.Event | None = None,
                         proposal: Any = None, read: str = "",
                         request_text: str = "") -> dict[str, Any]:
        """Ask before the first byte leaves; freeze who may receive it.

        ``read`` is what the local model said of the request ("" when it was
        not asked); Automatic does not send what it could not read.

        The computers connected now are the ones the person is told about: one
        that appears later does not receive anything for this request.
        """
        remote = [w for w in directory.available_workers()
                  if getattr(w, "source", "") != "local"]
        lookups = lookup["names"]
        # A search step this computer runs itself sends its query to public
        # sources: it is a lookup like the others.
        searches = [p.instruction for tid, p in plans.items()
                    if p.role == "search" and tid in packets]

        def lookup_agreed(names: list[str]) -> bool:
            """The lookups on their own, when no text is sent with them. The
            caller's ``ask`` knows the settings and the mode."""
            if not names:
                return True
            if ask is None:
                return not supervision.asks_lookup(cfg, personal=False)
            agreed = ask({"kind": "lookup", "lookups": names,
                          "topic": lookup["topic"]}) is True
            if cancel is not None and cancel.is_set():
                raise Cancelled("interrupted by the user")
            return agreed

        if not remote or not packets:
            directory.allowed_remote = set()
            return {"remote": False, "lookups": lookup_agreed(lookups + searches),
                    "how": "not needed: this computer's models answer it"}
        nodes = {str(w.node_id) for w in remote}
        off = not bool((cfg.get("privacy") or {}).get("ask_before_sending", True))
        how = "off in settings"
        if ask is None and not off:
            raise SendDeclined(NOT_ASKED)
        if ask is not None:
            # Also with the question switched off: Automatic keeps what looks
            # personal, and only the caller knows the mode.
            destinations = []
            for node_id in sorted(nodes):
                try:
                    seen = directory.classify_peer(node_id)
                except Exception:
                    seen = {}
                destinations.append({"id": node_id, "node": node_id[:12],
                                     "name": str(seen.get("member_name") or ""),
                                     "circle": str(seen.get("circle_name") or "")})
            swarm_cfg = cfg.get("swarm") or {}
            shown = consent_preview(
                [(tid, m, plans[tid].consumes) for tid, m in packets.items()],
                destinations, lookups, int(swarm_cfg.get("k_min", 1) or 1),
                roles={tid: plans[tid].role for tid in packets})
            shown["topic"] = lookup["topic"]
            shown["read"] = read
            if proposal is not None:
                # the parts as the model wrote them: what the person can correct
                shown["proposal"] = proposal.to_dict()
                shown["request_text"] = request_text      # never on the card
            agreed = ask(shown) is True
            if cancel is not None and cancel.is_set():
                raise Cancelled("interrupted by the user")
            if not agreed:
                raise SendDeclined(DECLINED)
            if not off:
                how = "approved by the person"
        # the card that showed the text listed the names too
        agreed_lookup = (lookup_agreed(lookups + searches)
                         if off or ask is None else True)
        directory.allowed_remote = nodes
        return {"remote": True, "how": how, "lookups": agreed_lookup}

    @staticmethod
    def _lookup_plan(plan, path: str, lane: str, cfg: dict[str, Any]) -> dict[str, Any]:
        """The item texts and topic :meth:`_evidence` would look up."""
        ev_cfg = cfg.get("evidence") or {}
        if not ev_cfg.get("enabled") or path != "enumerated" or lane != "PUBLIC":
            return {"names": [], "topic": ""}
        from . import evidence as ev
        items = {n: text for t in plan.tasks
                 for n, text in _item_texts(t.instruction).items()}
        first = (plan.tasks[0].instruction or "") if plan.tasks else ""
        preamble = re.split(r"^\s*[\[(]?\d{1,3}[\]).:]\s", first, maxsplit=1, flags=re.M)[0]
        return ev.lookup_plan(items, preamble, ev_cfg)

    @staticmethod
    def _evidence(plan, path: str, lang: str, lane: str, cfg: dict[str, Any]):
        """Public evidence per fragment (P2 prototype, ``evidence.enabled``).

        Only for enumerated batches of a PUBLIC request; only item texts are
        sent to the provider. Returns ``({task_id: block}, report)``.
        """
        ev_cfg = cfg.get("evidence") or {}
        if not ev_cfg.get("enabled"):
            return {}, None
        if path != "enumerated":
            return {}, {"skipped": "not an enumerated batch"}
        if lane != "PUBLIC":
            return {}, {"skipped": f"lane {lane}: nothing leaves for a public lookup"}
        from . import evidence as ev
        lang_ = lang if lang in ev.SUPPORTED_LANGS else "en"
        provider = ev.batch_provider(lang_, ev_cfg)
        items_by_task = {t.task_id: _item_texts(t.instruction) for t in plan.tasks}
        all_items = {n: text for items in items_by_task.values() for n, text in items.items()}
        started = time.monotonic()
        profile = None
        if ev_cfg.get("operation_aware", True) and plan.tasks:
            first = plan.tasks[0].instruction or ""
            preamble = re.split(r"^\s*[\[(]?\d{1,3}[\]).:]\s", first, maxsplit=1,
                                flags=re.M)[0]
            profile = ev.operation_profile(preamble)
        found, report = ev.gather(all_items, provider, int(ev_cfg.get("max_items", 24)),
                                  profile)
        report["ms"] = int((time.monotonic() - started) * 1000)
        blocks = {}
        for task_id, items in items_by_task.items():
            block = ev.render({n: found[n] for n in items if n in found}, lang_)
            if block:
                blocks[task_id] = block
        return blocks, report

    def _local_model_passages_allowed(self) -> bool:
        """Whether this device's configured model may receive passages."""
        from .. import egress
        destination = egress.model_destination(self.config())
        if destination.get("clase") == egress.THIRD_PARTY:
            return bool(egress.policy().third_party_passages)
        return True

    @staticmethod
    def _role_sources(resolved: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        """Executor material returned by search/corpus, with honest origin.

        Provenance comes from the destination the requester actually sent the
        task to (circle and member), never from a worker's self-description.
        """
        out: list[dict[str, Any]] = []
        fields = ("kind", "title", "span", "cite", "url", "snippet", "text",
                  "provider", "label", "score")
        for task_id, outcome in resolved.items():
            for meta in outcome.get("replica_meta") or []:
                executor = str(meta.get("executor") or "")
                if executor not in ("search", "corpus"):
                    continue
                for source in meta.get("sources") or []:
                    if not isinstance(source, dict):
                        continue
                    entry = {key: source.get(key) for key in fields
                             if source.get(key) not in (None, "")}
                    entry.update(task=task_id, node=str(meta.get("node") or ""),
                                 executor=executor,
                                 circle_id=str(meta.get("circle_id") or ""),
                                 circle_name=str(meta.get("circle_name") or ""),
                                 member_name=str(meta.get("member_name") or ""))
                    out.append(entry)
        return out

    def _public_query_for(self, text: str, project_id: str = "") -> str:
        """The requester's public-query guard, or a conservative fallback."""
        if self.public_query is not None:
            try:
                return str(self.public_query(text, project_id) or "")
            except Exception:
                return ""
        from .. import web_search
        try:
            detail = web_search.propose_query_details(text or "")
            query = str(detail.get("query") or "").strip()[:160]
            return query if query and not web_search.contains_private_terms(
                query, web_search.private_terms(text or "")) else ""
        except Exception:
            return ""

    def _local_fallback(self, task_id: str, message: dict[str, Any], max_tokens: int,
                        reason: str, *, passages: bool = False):
        """Run one packet on this device's model; ``None`` if there is none."""
        from ..p2p.worker import render_packet_prompt
        from .scheduler import Replica
        backend = LocalPromptBackend(self.local_stream, self.local_model)
        started = time.monotonic()
        # WP4b: a corpus result is treated as the requester's own passages. If
        # the local model is a third-party service without
        # privacy.third_party_passages, the egress gate raises inside
        # LocalPromptBackend and this fallback yields nothing, so the task
        # fails honestly instead of forwarding the passages.
        from .. import egress
        with egress.purpose(egress.PASSAGES if passages else egress.FRAGMENT):
            text = backend.generate(render_packet_prompt(message), max_tokens=max_tokens,
                                    temperature=0.2)
        if not text.strip():
            return None
        self.bus.publish("swarm.local_fallback", task=task_id, reason=reason[:160])
        return Replica(text=text, node_id="local", family="local", model=self.local_model,
                       elapsed_ms=int((time.monotonic() - started) * 1000),
                       telemetry={"local_fallback": True})

    @staticmethod
    def _validators(plan, path, outline) -> dict[str, Any]:
        """Content checks per task (scheduler ``validate``): a replica that
        fails is retried on another node, within ``k_max``."""
        out: dict[str, Any] = {}
        if path == "enumerated":
            for t in plan.tasks:
                items = _item_texts(t.instruction)
                if items:
                    out[t.task_id] = _ItemCheck(items)
        elif outline is not None:
            for i, sec in enumerate(outline.sections):
                if sec.kind == "table":
                    # A table section without a table is not usable (P3j.2:
                    # the water-cycle article came out with no table at all).
                    out[f"t{i}"] = lambda text: len(re.findall(
                        r"^\s*\|.*\|\s*$", text or "", re.M)) >= 3
                    continue
                floor = max(15, int(sec.words * 0.25))
                out[f"t{i}"] = lambda text, floor=floor: len((text or "").split()) >= floor
        return out

    @staticmethod
    def _assemble_composition(plan, outline, resolved, embedder):
        """Sections in outline order under the title; seams measured, never bridged."""
        import numpy as np
        texts = [composer.clean_section(resolved[t.task_id]["text"], outline.sections[i],
                                        outline.title)
                 for i, t in enumerate(plan.tasks) if t.task_id in resolved]
        seams = []
        if len(texts) >= 2:
            tails = [" ".join(t.split()[-60:]) for t in texts]
            heads = [" ".join(t.split()[:60]) for t in texts]
            vecs = np.asarray(embedder.embed(tails[:-1] + heads[1:]), dtype=float)
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            unit = vecs / np.where(norms == 0, 1.0, norms)
            k = len(texts) - 1
            for i in range(k):
                seams.append({"left": plan.tasks[i].task_id, "right": plan.tasks[i + 1].task_id,
                              "similarity": round(float(unit[i] @ unit[k + i]), 4),
                              "path": "splice"})
        return (composer.assemble(outline, texts), seams,
                "composition: ordered sections; transitions written by the workers "
                "(no bridges)")

    def _composer_applies(self, text: str, adm, swarm_cfg: dict[str, Any],
                          workers: list[Any]) -> bool:
        """P1 applies to a single composition of a stated length, when a local
        model can plan it and at least one worker (local pool or remote) can
        write sections."""
        if not swarm_cfg.get("composer_enabled", True) or adm.admitted:
            return False
        if self.local_stream is None or not self.local_model or not workers:
            return False
        if not admission_mod.is_composition(text):
            return False
        words = requested_words(text)
        return words is not None and words >= int(swarm_cfg.get("composer_min_words", 400))

    @staticmethod
    def _coherence(text: str, seams: list[dict[str, Any]], embedder_name: str) -> dict[str, Any]:
        from swarmbly_v0.metrics import entity_grid
        grid = entity_grid(text)
        return {"entity_grid": round(float(grid.score), 4),
                "entity_grid_note": "unreliable on short answers (whitepaper v2 L14)",
                "seam_free_sentence_fraction": None,
                "n_seams": len(seams),
                "mean_seam_similarity": (round(sum(s["similarity"] for s in seams)
                                               / len(seams), 4) if seams else None),
                "similarity_kind": ("lexical overlap (hash embedder)"
                                    if embedder_name.startswith("hash")
                                    else "embedding cosine"),
                "errors": {}}

    def _classify(self, text: str, privacy_cfg: dict[str, Any]) -> dict[str, Any]:
        """Tier before anything else. The per-request manual flag is
        authoritative (SPEC §15c.1); otherwise the configured default applies
        and automatic triage may raise it, never lower it (§15c.2)."""
        from swarmbly_v0 import classify
        manual = privacy_cfg.get("manual_tier")
        if manual in ("GLOBAL", "TRUSTED", "LOCAL"):
            try:
                d = classify(text, manual=manual.lower())
                return {"tier": d.tier, "source": "manual", "rationale": d.rationale}
            except ValueError as exc:  # TRUSTED without a resolvable swarm
                return {"tier": "TRUSTED", "source": "manual",
                        "rationale": f"{exc} — kept on this device"}
        default = str(privacy_cfg.get("tier") or "LOCAL").upper()
        try:
            d_tier, d_rationale = (lambda d: (d.tier, d.rationale))(classify(text, manual=None))
        except ValueError as exc:
            # Triage raised the request to TRUSTED but no trusted swarm is
            # configured (E_SWARM_UNKNOWN). SPEC §20: never fall back to GLOBAL.
            d_tier, d_rationale = "TRUSTED", (
                "regulated entities detected; no trusted swarm configured "
                f"(E_SWARM_UNKNOWN): {str(exc)[:120]}")
        tier = max((default, d_tier), key=lambda t: TIER_ORDER.get(t, 2))
        source = "auto" if tier == d_tier and tier != default else "config"
        return {"tier": tier, "source": source,
                "rationale": d_rationale if source == "auto"
                else f"configured default tier {default}"}

    @staticmethod
    def _lane(text: str) -> str:
        from .lane import classify
        return classify(text)

    @staticmethod
    def _route(text: str):
        from swarmbly_v0.router import is_decomposable
        return is_decomposable(text)

    def _loop(self):
        loop = getattr(self.nodes, "loop", None)
        if loop is None or not loop.is_running():
            raise RuntimeError("P2P loop not running")
        return loop

    def _clamp(self, max_tokens: int, workers: list[Any] | None = None) -> int:
        """Never ask more than the smallest worker policy allows (SPEC §12).

        ``workers`` are the peers this request may use (the local pool has no
        per-task limit); by default, every connected remote worker.
        """
        limits = []
        peers = workers if workers is not None else self.nodes.available_workers()
        for peer in peers:
            try:
                limit = int((peer.advertisement.get("policy") or {})
                            .get("max_tokens_per_task") or 0)
            except (TypeError, ValueError):
                limit = 0
            if limit:
                limits.append(limit)
        return min([max_tokens] + limits)

    @staticmethod
    def _budget(model_cfg: dict[str, Any], request, n_tasks: int, whole: bool) -> int:
        """Output tokens to ask of each task, from the length the user asked for.

        A fixed 400 tokens per fragment truncated a requested 800-word essay
        (diagnosis 2026-10-15, finding 3b). Whole-request replicas get the
        model's full ``max_tokens``; fragments get the configured fragment
        budget. Either way, an explicit length raises the budget to
        ``1.5 × target / n_tasks`` (headroom for the language's token rate).
        """
        full = int(model_cfg.get("max_tokens", 1024))
        base = full if whole else int(model_cfg.get("max_tokens_per_fragment",
                                                    min(400, full)))
        if request.length_explicit:
            needed = int(LENGTH_HEADROOM * request.contract.target_length_tokens
                         / max(1, 1 if whole else n_tasks)) + 1
            base = max(base, needed)
        return max(16, min(base, MAX_BUDGET_TOKENS))

    def _embedder(self):
        """Seam/agreement similarity: the ``embeddings`` role, else the old switch.

        Generated fragments can quote the user's passages, so a role on a
        third-party server follows the same two authorisations as retrieval
        (and refuses before sending).  With no role configured the previous
        behaviour is kept exactly: ``model.embedder=hash`` is lexical, and
        ``server`` uses ``/v1/embeddings`` at ``model.backend_url``.
        """
        model_cfg = self.config()["model"]
        from .. import roles
        if roles.embeddings_configured(self.config()):
            choice = roles.choose("embeddings", self.config(), None, "",
                                  passages=True)
            if choice.backend is not None:
                from ..inference.embeddings import DocumentEmbedder
                from swarmbly_v0 import HashEmbedder
                suffix = " (fallback: local)" if choice.note else ""
                return (DocumentEmbedder(choice.backend, HashEmbedder()),
                        f"server:{choice.model}{suffix}")
            from swarmbly_v0 import HashEmbedder
            note = choice.note or "no embeddings backend"
            return HashEmbedder(), f"hash (lexical, not semantic; {note})"
        if model_cfg.get("embedder") == "server":
            try:
                from swarmbly_v0 import HashEmbedder
                from ..inference.embeddings import DocumentEmbedder, openai_embedder
                model = str(model_cfg.get("embed_model") or "nomic-embed-text")
                client = openai_embedder(
                    model, str(model_cfg.get("backend_url") or "http://127.0.0.1:11434"),
                    api_key=str(model_cfg.get("api_key") or "not-needed"))
                return DocumentEmbedder(client, HashEmbedder()), "server:" + model
            except Exception:
                pass
        from swarmbly_v0 import HashEmbedder
        return HashEmbedder(), "hash (lexical, not semantic)"

    def _tau_sem(self) -> float:
        return float(self.config()["swarm"].get("tau_sem", 0.5))

    def _tau_source(self, embedder_name: str) -> str:
        return (f"placeholder:{self._tau_sem()} — uncalibrated for {embedder_name}; "
                "SPEC §14 requires calibration per embedder")


def _task_label(task: Any) -> str:
    """A short, human name for a plan step that is not part of a team."""
    text = " ".join(str(getattr(task, "instruction", "") or "").split())
    return f"{getattr(task, 'task_id', '')}: {text[:60]}" if text \
        else str(getattr(task, "task_id", ""))


# D-019: stable reason codes are translated for the answer; the metadata keeps
# the code so the UI and reports do not depend on prose.
_REASONS = {
    "en": {
        "role_unavailable": "the role is unavailable (no worker advertises it)",
        "no_worker": "no worker was available",
        "deadline": "the deadline expired",
        "policy_refusal": "refused by the privacy or role policy",
        "node_lost": "the worker was lost",
        "blocked": "blocked by an earlier step",
        "cancelled": "cancelled",
        "failed": "failed",
    },
    "es": {
        "role_unavailable": "el rol no está disponible (ningún nodo lo anuncia)",
        "no_worker": "no había ningún nodo disponible",
        "deadline": "se agotó el plazo",
        "policy_refusal": "rechazado por la política de privacidad o de rol",
        "node_lost": "se perdió el nodo",
        "blocked": "bloqueado por un paso anterior",
        "cancelled": "cancelado",
        "failed": "falló",
    },
}


def _reason_text(reason: str, lang: str | None) -> str:
    table = _REASONS.get(str(lang or "en"), _REASONS["en"])
    return table.get(str(reason or "failed"), table["failed"])


def _missing_note(lang: str | None, steps: list[dict[str, Any]]) -> str:
    """The honest trailing note: completed steps stay, missing ones are named."""
    names = {str(step.get("step")): str(step.get("name") or step.get("step"))
             for step in steps}
    if str(lang or "en") == "es":
        lines = ["No se pudieron completar algunos pasos:"]
    else:
        lines = ["Some steps could not be completed:"]
    for step in steps:
        blocked = [names.get(str(dep), str(dep))
                   for dep in step.get("blocked_by") or []]
        if blocked:
            line = (f"- {step.get('name') or step.get('step')}: bloqueado por "
                    f"{', '.join(blocked)}"
                    if str(lang or "en") == "es" else
                    f"- {step.get('name') or step.get('step')}: blocked by "
                    f"{', '.join(blocked)}")
        else:
            line = (f"- {step.get('name') or step.get('step')}: "
                    f"{_reason_text(str(step.get('reason') or ''), lang)}")
        lines.append(line)
    return "\n".join(lines)


def _is_truncated(replica, budget: int | None) -> bool:
    """The generation stopped at its token budget rather than finishing.

    ``finish_reason == "length"`` when the worker reports it (app ≥ 0.2.1);
    otherwise output tokens at ≥ 98 % of the budget.
    """
    telemetry = getattr(replica, "telemetry", None) or {}
    reason = str(telemetry.get("finish_reason") or "")
    if reason:
        return reason == "length"
    tokens = telemetry.get("tokens_out")
    try:
        return bool(budget) and tokens is not None and int(tokens) >= 0.98 * int(budget)
    except (TypeError, ValueError):
        return False


LENGTH_TOLERANCE = 0.3


def _select_whole(replicas, meta, embedder, lang: str | None,
                  required: list[str] | None = None, target_words: int | None = None,
                  critical: list[str] | None = None):
    """Pick one complete replica: request language, then the names the
    section must carry (the presenter), then within ±30 % of the section's
    word target, then the other requirement words, then not truncated, then
    (outside the band) the closest length — tables have no word target —
    then the document medoid (highest mean cosine to the others).

    The length term (P3d.2, 22 Oct 2026): with the medoid alone the
    Galápagos speech came out 25 % short and the water-cycle article 29 %
    long, while a replica of the right length was available for most
    sections."""
    import numpy as np

    from ..lang import detect_language
    vectors = np.asarray(embedder.embed([r.text for r in replicas]), dtype=float)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    unit = vectors / np.where(norms == 0, 1.0, norms)
    sims = unit @ unit.T
    k = len(replicas)
    centrality = [(float(sims[i].sum() - sims[i, i]) / (k - 1)) for i in range(k)]
    langs = [detect_language(r.text) for r in replicas]
    lowered = [r.text.casefold() for r in replicas]
    met = [sum(1 for key in (required or []) if key in lowered[i]) for i in range(k)]
    words = [len(r.text.split()) for r in replicas]
    error = [abs(words[i] - target_words) / target_words if target_words else 0.0
             for i in range(k)]
    fits = [e <= LENGTH_TOLERANCE for e in error]
    # Within the band length is not a criterion; outside it the closer wins
    # (P3f.2: 195 and 83 words for a 144-word section, the 83 was chosen).
    names = [sum(1 for key in (critical or []) if key in lowered[i]) for i in range(k)]
    # Names first (the presenter), then length: counting the other required
    # words before length favoured the longest replica (P3g.2: 164 words
    # chosen over 73 for a 99-word section; the report came out +41 %).
    keys = [((langs[i] == lang) if lang else True, names[i], fits[i], met[i],
             not meta[i]["truncated"], -(0.0 if fits[i] else error[i]), centrality[i],
             -int(replicas[i].elapsed_ms or 0)) for i in range(k)]
    chosen = max(range(k), key=lambda i: keys[i])
    ranking = sorted(range(k), key=lambda i: keys[i], reverse=True)
    return chosen, {
        "ranking": ranking,
        "policy": ("whole replica: language match, then required names, then "
                   "length within ±30 % of the target, then requirement words, "
                   "then complete, then closest length, then document medoid"),
        "target_words": target_words,
        "chosen": chosen, "chosen_family": replicas[chosen].family,
        "candidates": [{"family": replicas[i].family, "language": langs[i],
                        "truncated": meta[i]["truncated"],
                        "requirements_met": met[i], "names_met": names[i],
                        "words": words[i],
                        "length_fits": fits[i],
                        "centrality": round(centrality[i], 4)} for i in range(k)],
    }


_ITEM_LINE = re.compile(r"^\s*[\[(]?(\d{1,3})[\]).:]\s+(.+?)\s*$", re.M)
_TABLE_ROW = re.compile(r"^\s*\|\s*\**(\d{1,3})\**\s*\|(.*?)\|?\s*$", re.M)
MAX_ITEM_ANSWER_WORDS = 4      # an answer on the line after its item is short
# A model that cannot answer sometimes returns only its table's header (or the
# separator under it). That is not an answer for any item (T10.17).
_HEADER_CELLS = frozenset("""
# nº n° no. number num item items elemento elementos
answer respuesta result resultado value valor status estado
""".split())
_SEPARATOR_CELL = re.compile(r"^:?-{3,}:?$")


def _table_cells(line: str) -> list[str]:
    text = str(line or "").strip()
    if not text.startswith("|"):
        return []
    return [cell.strip(" \t*_`>\"'«»") for cell in text.strip("|").split("|")]


def _is_separator_row(line: str) -> bool:
    cells = _table_cells(line)
    return bool(cells) and all(_SEPARATOR_CELL.fullmatch(cell or "") for cell in cells)


def _is_header_row(line: str) -> bool:
    """A header row: every cell is a label, at least one is a known heading.

    Data cells such as "Aliso" or "9" do not make a header, and a row with a
    number in its first cell is data (even if a later cell says "Answer").
    """
    text = str(line or "").strip()
    if not text.startswith("|"):
        return False
    cells = _table_cells(text)
    if not cells or any(not cell for cell in cells):
        return False
    folded = [cell.casefold().strip(" .:") for cell in cells]
    if any(cell and _SEPARATOR_CELL.fullmatch(cell) for cell in folded):
        return False
    known = [cell in _HEADER_CELLS for cell in folded]
    if any(known) and all(
            cell in _HEADER_CELLS or cell == "#" or re.fullmatch(r"\d{1,3}", cell)
            for cell in folded):
        return True
    return any(known) and all(
        cell in _HEADER_CELLS or cell == "#"
        or re.fullmatch(r"[^\W\d_][\w .áéíóúñü-]{0,24}", cell, re.I)
        for cell in cells)


def _is_table_header_or_separator(text: str) -> bool:
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    return bool(lines) and all(_is_separator_row(line) or _is_header_row(line)
                              for line in lines)
_LABEL_ANYWHERE = re.compile(r"(?:^|(?<=\s))[\[(]?(\d{1,3})[\]).:]\**\s+")
# A label left inside a value: "1. 7. libro" (renumbered from 1 with the
# original number kept, P3d.1) or "7.* Asunción".
_RESIDUAL_LABEL = re.compile(r"^[\[(]?\d{1,3}[\]).:]\**\s+")
_STRIP = " \t*_`#>\"'“”«»"


def _item_texts(instruction: str) -> dict[int, str]:
    """``{number: item text}`` for the numbered items of one fragment.

    The upstream planner appends its integration suffix to the last line of
    the last fragment ("8. 7000 m Close the answer; …"); workers never see it
    (``localise_instruction`` removes it), and neither does the item list
    (P3e.1, 22 Oct 2026: item 8 was shown with the English suffix)."""
    from .packets import UPSTREAM_INTEGRATION_SUFFIX
    text = instruction or ""
    if text.endswith(UPSTREAM_INTEGRATION_SUFFIX):
        text = text[: -len(UPSTREAM_INTEGRATION_SUFFIX)]
    return {int(m.group(1)): m.group(2) for m in _ITEM_LINE.finditer(text)}


def _item_echo_span(text: str, start: int, item_text: str) -> tuple[int, int] | None:
    """Where ``item_text`` is echoed right after a label, if it is.

    A model that repeats the item keeps its own numbers ("1. Ficha 2: … 9");
    the ``2:`` inside that text is not a second item label.  Returns the span
    so the caller can ignore labels that fall inside it.
    """
    item = item_text.strip(_STRIP).rstrip(".;,")
    if not item:
        return None
    for needle in (item, item[:40]):
        if not needle:
            continue
        found = re.search(re.escape(needle), text[start:start + len(needle) + 8],
                          re.IGNORECASE)
        if found:
            return start + found.start(), start + found.end()
    return None


def _starts_other_item(line: str, n: int, items: dict[int, str]) -> bool:
    """Whether a line opens with another requested item's code or text.

    The "answer on the next line" fallback used to take the next row's code
    and value as the previous item's answer (1. K-12 / K-15. Colmenar…). A
    line that names a different item is the next row, not this one's answer.
    """
    folded = str(line or "").strip().casefold()
    if not folded:
        return False
    for other, text in items.items():
        if int(other) == int(n):
            continue
        needle = str(text or "").strip(_STRIP).rstrip(".;,").casefold()
        if not needle or not folded.startswith(needle):
            continue
        rest = folded[len(needle):]
        if not rest or rest[0] in " \t.:;,)]}-–—":
            return True
    return False


def _parse_items(text: str, items: dict[int, str]) -> dict[int, str]:
    """A replica's answer per item: first occurrence of each wanted label.

    Values that only repeat the item's own text are not answers (a replica
    that re-lists its input); "Item: value", "Item – value" and "Item = value"
    keep the value. Items without a number label are found by a line that
    starts with the item's own text ("* 100 m = 0,1 km"), as small models
    often answer with bullets.
    """
    found: dict[int, str] = {}
    text = text or ""
    matches = list(_LABEL_ANYWHERE.finditer(text))
    for i, m in enumerate(matches):
        n = int(m.group(1))
        if n not in items or n in found:
            continue
        # Labels inside the item's own echoed text ("Ficha 2:") are not new
        # items: skip them before choosing where this item's answer ends.
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        echo = _item_echo_span(text, m.end(), items[n])
        if echo is not None:
            j = i + 1
            while j < len(matches) and matches[j].start() < echo[1]:
                j += 1
            end = matches[j].start() if j < len(matches) else len(text)
        lines = [ln for ln in text[m.end():end].split("\n")]
        value = _item_value(lines[0], items[n])
        if not value and len(lines) > 1:
            # "4. Iguana marina\n- reptil": the label repeats the item and the
            # answer is on the next line (qwen2.5:3b, P3h.1).
            nxt = next((ln for ln in lines[1:] if ln.strip(_STRIP + "-•")), "")
            bare = re.sub(r"^\s*[-*•]\s*", "", nxt).strip()
            short = len(bare.split()) <= MAX_ITEM_ANSWER_WORDS and not bare.endswith(":")
            if nxt and short and _starts_other_item(bare, n, items):
                short = False
            value = _item_value(bare, items[n]) if nxt and short else ""
        if value:
            found[n] = value
    # Markdown table rows whose first cell is the item number:
    # "| 7 | Pingüino de Galápagos | Ave |" (P3l.1: a model answered the
    # whole batch as a table).
    for row in _TABLE_ROW.finditer(text):
        n = int(row.group(1))
        if n in items and n not in found:
            if _is_header_row(row.group(0)) or _is_separator_row(row.group(0)):
                continue
            cells = [c.strip(_STRIP) for c in row.group(2).split("|")]
            cells = [c for c in cells if c and c.casefold() != items[n].strip(_STRIP).casefold()]
            if cells and not all(_SEPARATOR_CELL.fullmatch(c or "") for c in cells):
                value = _item_value(cells[-1], items[n]) or cells[-1]
                if not _is_table_header_or_separator(value):
                    found[n] = value
    missing = [n for n in items if n not in found]
    if missing:
        for line in text.splitlines():
            bare = re.sub(r"^\s*[-*•]\s*", "", line).strip(_STRIP)
            for n in missing:
                item = items[n].strip(_STRIP).rstrip(".;,")
                if n not in found and item and bare.casefold().startswith(item.casefold()):
                    value = _item_value(bare, items[n])
                    if value:
                        found[n] = value
    if not found and matches:
        # Renumbered from 1 ("1. large 2. small …" for items 19–24, P3c.1):
        # accepted only when the labels are exactly 1..k for k items.
        order = sorted(items)
        labels = [int(m.group(1)) for m in matches]
        # Only the first run 1..k counts: a model that repeats its answer in a
        # code fence ("1. Ave 2. Anfibio ```markdown 1. Ave 2. Anfibio```")
        # restarts the numbering (P3j.1).
        run = 0
        while run < len(labels) and labels[run] == run + 1:
            run += 1
        if run == len(order):
            for i, m in enumerate(matches[:run]):
                end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                value = _item_value(text[m.end():end].split("\n")[0], items[order[i]])
                if value:
                    found[order[i]] = value
    if not found and not matches:
        # No labels at all, one answer per line in item order ("Reptil\nAve\nPez"):
        # accepted only when the line count matches the item count exactly
        # (P3c.1, 22 Oct 2026: correct answers rejected for lacking numbers).
        lines = [re.sub(r"^\s*[-*•]\s*", "", ln).strip(_STRIP).rstrip(".;,")
                 for ln in text.split("```")[0 if not text.lstrip().startswith("```") else 1]
                 .splitlines()]
        lines = [ln for ln in lines if ln and ln.lower() not in ("markdown", "md", "text")
                 and not ln.endswith(":")
                 and not _is_table_header_or_separator(ln)
                 and not _is_separator_row(ln)]
        if len(lines) == len(items):
            for n, line in zip(sorted(items), lines):
                value = _item_value(line, items[n])
                if value:
                    found[n] = value
    return found


_SEPARATOR = re.compile(r"\s[:–—=→-]\s|:\s")


def _substituted_number(text: str, item: str) -> str:
    """The number a model put in the item's place ("Ficha 2" → "Ficha 9")."""
    found = re.search(r"\d+", item)
    if not found:
        return ""
    pattern = (re.escape(item[:found.start()]) + r"(\d{1,6})"
               + re.escape(item[found.end():]))
    match = re.search(pattern, text or "", re.IGNORECASE)
    return match.group(1) if match else ""


def _parse_single_item(text: str, item: str) -> str:
    """The one answer of a single-item prompt.

    A model may label it with the item's own number ("2. Ficha 2: … 9") or
    rewrite the item with the answer in place ("Ficha 9: …"), so read a table
    row first, then the labelled value, then the substituted number.
    """
    text = text or ""
    if _is_table_header_or_separator(text):
        return ""
    # A single-row table may keep the item's own number in the first cell
    # ("| 2 | 9 |" for "Ficha 2"): read the last cell, not the row label.
    for row in _TABLE_ROW.finditer(text):
        if _is_header_row(row.group(0)) or _is_separator_row(row.group(0)):
            continue
        cells = [c.strip(_STRIP) for c in row.group(2).split("|")]
        cells = [c for c in cells
                 if c and c.casefold() != item.strip(_STRIP).rstrip(".;,").casefold()]
        if cells and not all(_SEPARATOR_CELL.fullmatch(c or "") for c in cells):
            value = _item_value(cells[-1], item) or cells[-1]
            if value and not _is_table_header_or_separator(value):
                return value
    parsed = _parse_items(text, {1: item})
    if 1 in parsed:
        value = parsed[1]
        # "Ficha" from "1. Ficha 9: …" is the item's own start, not an answer.
        if not (value and item.casefold().startswith(value.casefold())):
            return value
    substituted = _substituted_number(text, item)
    if substituted:
        return substituted
    for line in text.splitlines():
        if _is_table_header_or_separator(line) or _is_separator_row(line):
            continue
        bare = re.sub(r"^\s*[-*•]\s*", "", line).strip()
        bare = re.sub(r"^\s*[\[(]?\d{1,3}[\]).:]\s*", "", bare).strip()
        value = _item_value(bare, item)
        if value and value.casefold() != item.strip(_STRIP).rstrip(".;,").casefold():
            return value
    return ""


def _item_value(raw: str, item_text: str) -> str:
    value = re.sub(r"\*\*|__", "", raw.split("```")[0])     # "**12.5** km" (P3j.1)
    value = value.strip(_STRIP).rstrip(".;,").strip(_STRIP)
    value = _RESIDUAL_LABEL.sub("", value).strip(_STRIP)
    item = item_text.strip(_STRIP).rstrip(".;,")
    if value.casefold().startswith(item.casefold()):
        value = value[len(item):].lstrip(" .,:;:-–—=→*_`\"'").strip(_STRIP)
    elif _SEPARATOR.search(value):
        value = _SEPARATOR.split(value)[-1].strip(_STRIP)
    value = value.rstrip(".;,").strip()
    if not value or value.casefold() == item.casefold():
        return ""
    if _is_table_header_or_separator(value) or _is_separator_row(value):
        return ""
    return value


class _ItemCheck:
    """Quality check of a batch replica: at least half its items answered.
    ``explain`` goes into the rejected attempt's note (P3f: a correct-looking
    replica was rejected and the reason could not be reconstructed)."""

    def __init__(self, items: dict[int, str]):
        self.items = items
        self.need = max(1, -(-len(items) // 2))

    def __call__(self, text: str) -> bool:
        return len(_parse_items(text, self.items)) >= self.need

    def explain(self, text: str) -> str:
        parsed = _parse_items(text, self.items)
        out = (f"items {min(self.items)}-{max(self.items)}: read "
               f"{sorted(parsed) or 'none'}, need {self.need}")
        if not parsed:
            # Hidden characters do not survive the whitespace-collapsed
            # preview (P3h.1: "1. 5. sol - sun …" read as nothing).
            out += f"; raw {ascii((text or '')[:48])}"
        return out


def _with_block(instruction: str, block: str) -> str:
    """The fragment's items, then an evidence block (before the directive
    that ``localise_instruction`` appends)."""
    if not block:
        return instruction
    from .packets import UPSTREAM_INTEGRATION_SUFFIX
    text = instruction
    if text.endswith(UPSTREAM_INTEGRATION_SUFFIX):
        text = text[: -len(UPSTREAM_INTEGRATION_SUFFIX)]
    return f"{text.rstrip()}\n\n{block}"


def _no_answer(n: int, item: str, lang: str | None) -> str:
    from ..lang import strings
    return f"{n}. {item.strip(_STRIP)} — {strings(lang)['no_answer']}"


def _normalise_items(text: str, items: dict[int, str], lang: str | None = None,
                     rejected: bool = False) -> str:
    """One ``n. value`` line per item, when at least half parse; an item
    without an answer is marked as such, never invented. Below half, the text
    as given (an answer in prose, "Todas son aves."), unless the replica
    failed the quality check: its raw text is not shown (P3d.1: an echoed
    list and "En formato markdown, esto se vería así: ```" reached the
    answer)."""
    parsed = _parse_items(text, items)
    if len(parsed) * 2 < len(items) and not rejected:
        return text
    return "\n".join(f"{n}. {parsed[n]}" if n in parsed else _no_answer(n, items[n], lang)
                     for n in sorted(items))


_NUMBER = re.compile(r"\s*(-?\d+(?:[.,]\d+)?)(?!\d)")


def _vote_key(value: str) -> str:
    """What two answers must share to count as the same vote.

    Numbers compare by value ("1.5" = "1.5 km" = "1,5"; after "=" the result
    is taken), and a one-word answer by its singular ("Aves" = "ave"): in
    P3h.1 every fragment of the length batch went to a tie-break over units
    alone.
    """
    text = value.casefold()
    if "=" in text:
        text = text.rsplit("=", 1)[1]
    number = _NUMBER.match(text)
    if number:
        return "#" + format(float(number.group(1).replace(",", ".")), "g")
    key = re.sub(r"[^\w]+", " ", text).strip()
    if " " not in key and len(key) > 3:
        if key.endswith("es") and key[-3] in "lrnd":
            key = key[:-2]
        elif key.endswith("s"):
            key = key[:-1]
    return key


def _split_items(replicas, items: dict[int, str]) -> list[int]:
    """Items that two replicas both answer, differently."""
    a, b = (_parse_items(r.text, items) for r in replicas[:2])
    return [n for n in sorted(items)
            if n in a and n in b and _vote_key(a[n]) != _vote_key(b[n])]


def _vote_items(replicas, items: dict[int, str], ranking: list[int],
                lang: str | None = None):
    """Majority vote per numbered item; ``None`` when replicas are unparseable."""
    parsed = [_parse_items(r.text, items) for r in replicas]
    if sum(len(p) for p in parsed) < 0.5 * len(items) * len(replicas):
        return None
    rank = {idx: pos for pos, idx in enumerate(ranking)}
    # Answers read by position carry no item numbers; a model that reorders
    # them ("6. Pez / 5. Aves / 4. Reptil" without the numbers) would map
    # them to the wrong items (P3g.1). In a tie they lose to labelled ones.
    labelled = [_LABEL_ANYWHERE.search(r.text or "") is not None for r in replicas]
    lines, report, missing = [], [], []
    for n in sorted(items):
        votes: dict[str, list[int]] = {}
        for idx, answers in enumerate(parsed):
            if n in answers:
                votes.setdefault(_vote_key(answers[n]), []).append(idx)
        if not votes:
            missing.append(n)
            lines.append(_no_answer(n, items[n], lang))
            continue
        best = max(votes.values(), key=lambda idxs: (len(idxs),
                                                     sum(labelled[i] for i in idxs),
                                                     -min(rank[i] for i in idxs)))
        winner = min(best, key=lambda i: (not labelled[i], rank[i]))
        value = parsed[winner][n]
        lines.append(f"{n}. {value}")
        report.append({"item": n, "value": value,
                       "agreement": round(len(best) / len(replicas), 4),
                       "distinct_answers": len(votes)})
    return "\n".join(lines), {
        "policy": "item vote: majority per numbered item, ties to numbered answers, "
                  "then to the best-ranked replica (language, complete, document "
                  "medoid)",
        "items": report, "missing_items": missing,
        "mean_item_agreement": (round(sum(r["agreement"] for r in report) / len(report), 4)
                                if report else None),
    }


def _order(task_id: str) -> int:
    digits = "".join(ch for ch in task_id if ch.isdigit())
    return int(digits) if digits else 0


def _topological_levels(plan) -> list[set[str]]:
    return _topological_levels_from({t.task_id: tuple(t.depends_on) for t in plan.tasks})


def _topological_levels_from(deps: dict[str, tuple[str, ...]]) -> list[set[str]]:
    remaining = {tid: set(d) for tid, d in deps.items()}
    levels: list[set[str]] = []
    while remaining:
        level = {tid for tid, d in remaining.items() if not d}
        if not level:
            raise ValueError("plan has a cycle")
        levels.append(level)
        remaining = {tid: d - level for tid, d in remaining.items() if tid not in level}
    return levels
