"""Persistent configuration (JSON in the data directory).

Defaults prioritize safety and stability: LOCAL tier, LAN and internet off,
no worker participation, LCE C0, nothing trains. The three general profiles
(Automatic / Custom / Advanced) select presets; every value stays user-editable
and reversible.
"""

from __future__ import annotations

import copy
import ipaddress
import json
import os
import re
import threading
from typing import Any
from urllib.parse import urlsplit

from .paths import DataDirs

# Anthropic's public API root; inference/anthropic.py appends /v1/messages.
ANTHROPIC_DEFAULT_URL = "https://api.anthropic.com"

DEFAULTS: dict[str, Any] = {
    "language": "en",                 # en | es (UI default language)
    "theme": "dark",
    "data_dir": None,                 # None -> platform default
    "output_dir": None,               # None -> <data_dir>/output
    "autostart": False,
    "log_retention_days": 30,
    "reduce_motion": False,
    "setup_completed": False,
    "api": {
        "host": "127.0.0.1",           # local-only admin interface
        "port": 8765,
    },
    "model": {
        "backend": "auto",            # auto | ollama | openai_compat | anthropic
        "backend_url": "",            # e.g. http://127.0.0.1:11434 (ollama) or .../v1
        "api_key": "",                # for servers that need one (OpenAI-compatible, Anthropic)
        "model_name": "",             # empty -> auto pick
        "max_tokens": 1024,
        "temperature": 0.2,
        "think": None,                # Ollama: false turns off a reasoning model's thinking (None: not sent)
        "context_min": 8192,          # Ollama num_ctx: never below this (Ollama's own default is 4096)
        "context_max": 32768,         # ... and never above (memory grows with it)
        "think_budget": 6144,         # tokens a reasoning model may think before its answer
        "think_fallback": True,       # T15.2: budget spent with no answer → once more without reasoning
        "think_skip_simple": True,    # T15.2: no reasoning for batches and one short sentence (Reasoning switch unset)
        "embedder": "hash",           # hash (lexical) | server (Ollama /embeddings)
        "embed_model": "nomic-embed-text",
        "max_tokens_per_fragment": 400,
        "multi_model": False,         # several local models (local consensus/workers)
        "local_models": [],           # models used for local multi-model processing
        "local_parallel": 1,          # local models generating at the same time
    },
    "swarm": {
        "mode": "local",              # local | lan | internet | auto
        "lan_enabled": False,
        "internet_enabled": False,
        "discovery_enabled": False,   # mDNS announce/browse only when LAN is on
        "worker_enabled": False,
        "worker_allow_lan": True,
        "worker_allow_internet": False,
        "worker_max_concurrent": 1,
        "worker_only_idle": False,
        "worker_max_tokens_per_task": 800,
        "worker_models": [],          # models offered to others (empty: the chat model)
        "worker_paused": False,
        "worker_only_plugged": False, # serve others only on AC power (laptops)
        "worker_max_task_seconds": 120,
        "max_concurrency": 4,         # simultaneous micro-tasks in flight (client)
        "k_min": 1,                   # replicas dispatched up front (k_epist)
        "k_max": 2,                   # ceiling incl. hedges and retries (k_avail)
        "n_fragments_max": 4,         # upper bound on N; N itself is derived
        "rho_target": None,           # v0.3: ρ is derived and reported, not set
        "tau_sem": 0.5,               # placeholder seam threshold (flagged in reports)
        "timeout_ms": 60000,
        "hedge_fallback_ms": 30000,   # hedge timer until p95 data exists
        "max_retries": 1,
        "discovery_ttl_s": 300,
        "p2p_host": "0.0.0.0",        # P2P listener (independent of the admin API)
        "p2p_port": 9765,
        "rendezvous": [],             # rendezvous endpoints (Phase 3)
        # P1 composition planner: a single composition of at least
        # composer_min_words is planned into sections by the local model.
        "composer_enabled": True,
        "composer_min_words": 400,
        "composer_max_sections": 6,
        "composer_length_factor": 0.8,  # provisional: small models overshoot (P3.2)
        # Heterogeneous swarms (P3b): models below this size (from the tag) are
        # not used while larger ones exist; batches keep ≥ N items per fragment.
        "min_model_params_b": 1.5,
        "min_items_per_fragment": 3,
        # 0.10.0b2: an enumerated batch with an explicit per-item operation in
        # any language ("para cada", "for each") is fragmented even when the
        # English-only upstream router scores it below its threshold.
        "per_item_batches": True,
        # Two batch replicas that disagree on an item get a third (P3g).
        "tie_break": True,
        # 0.11.0: the local model decides, in any language, whether a request
        # divides, writes the parts and says when it sees something personal.
        # Off: only the older rules (English cues, numbered lists).
        "understand": True,
        # Empty: qwen3.5:9b when it is installed and fits beside the chat
        # model (it read requests best when measured), else the chat model.
        "understand_model": "",
        # A free computer takes over a part another has not finished by then.
        "part_wait_s": 15,
        # This computer works on parts too, next to the others.
        "own_model_helps": True,
    },
    # 3.4 recipe 4: a pasted or CSV list is user-authored data. The ceiling is
    # validated here, not in the web UI.
    "recipes": {
        "list_max_items": 200,
        # Recipe 5: data with code. The model sees headers and at most
        # ``code_max_sample_rows`` rows per table; the script and correction
        # ceilings are server-side, not UI hints.
        "code_max_files": 5,
        "code_max_script_chars": 20000,
        "code_max_corrections": 2,
        "code_max_sample_rows": 5,
        # A spreadsheet is copied into /data before the script runs; keep the
        # source and its copy bounded independently of the guest's /out limit.
        "code_max_file_bytes": 256 * 1024 * 1024,
    },
    # 3.4 tools. Author search is off until the user approves the exact name
    # for a call; MCP servers are configured and started from Settings.
    "tools": {
        "author": {
            "enabled": False,
        },
        # 3.4, D-011: the agent loop that lets the model propose MCP tool
        # calls. Every call still needs the user's yes (or a standing yes for
        # a local MCP tool in this project). The step and tool-call ceilings
        # are hard upper bounds, not UI hints: D-011 says at most 8 steps.
        "agent": {
            "max_steps": 8,
            "max_tool_calls": 8,
            "max_observation_chars": 4000,
        },
    },
    # 3.5, D-015: trusted circles. New installs admit peers only through a
    # valid shared circle manifest; an upgrade from 3.4 keeps the old LAN
    # admission ("my own devices") and shows a notice until the user chooses.
    "circle": {
        "admission_mode": "circle",   # circle | own_devices
        "notice_pending": False,      # upgrade notice, cleared when acknowledged
        "node_name": "",              # display name in manifests ("" = host name)
        # 0.10: the relay «Connect with someone» uses, as host:port#sha256=pin
        # ("" = the relay of a circle this node is in, if any).
        "default_relay": "",
        "manifest_ttl_days": 30,      # owner re-signs a manifest after this
        "invitation_ttl_s": 604800,   # invitation lifetime (7 days)
        # D-017: in the explicit my-own-devices mode, document passages may
        # reach a peer only with this switch on. It never reuses
        # privacy.third_party_passages (that one is about model services), and
        # per-circle circle_passages defaults off as well.
        "own_devices_passages": False,
        # 3.5, WP3 / D-016, D-023: the owner's relay manifest spool. The
        # prototype relay reloads a signed file before every registration and
        # pair; the App writes each new signed version here (atomically). If
        # the relay runs on another host, the operator syncs this directory.
        "relay_publish_dir": "",
        # A relayed pairing is the fallback: direct addresses get this short
        # timeout each before the relay is asked.
        "reach_timeout_s": 2.0,
        # A relayed pairing is the fallback; this bounds the outer TLS +
        # registration + pair + inner TLS attempt.
        "relay_timeout_s": 8.0,
        # 3.5, D-023: the owner pushes each new signed manifest over a
        # registered connection. Backoff while the relay is unreachable; a
        # refusal such as unknown_circle keeps the newest version queued and
        # retries slowly so the operator's bootstrap can catch up.
        "relay_push_backoff_s": 1.0,
        "relay_push_backoff_max_s": 30.0,
        "relay_push_refusal_retry_s": 300.0,
        # Bounded per-node relay connections (one acceptor per circle/relay
        # plus short-lived initiators).
        # 0.10.0b8: when the circle's relay answers, connect to its members
        # without waiting for the first question.
        "connect_on_start": True,
        "relay_max_connections": 4,
    },
    # 0.9.0: opt-in update notice. Off by default and explained in Settings:
    # when on, one public GET to the official GitHub releases API every 24 h
    # (and at start), no identifier and no telemetry. A download is verified
    # against the release's SHA256SUMS and never installed automatically.
    "updates": {
        "enabled": False,
        "api_url": ("https://api.github.com/repos/Sebastardito/SwarmblyApp/"
                    "releases/latest"),
        "check_interval_h": 24,
        "dismissed_version": "",
    },
    # 3.5, D-020: reciprocity credits are signed, non-transferable receipts.
    # One receipt is one indivisible courtesy unit; it expires and can only be
    # spent by the named worker, in the same circle. No transfer, no market.
    "credits": {
        "enabled": True,
        "receipt_ttl_days": 90,       # default lifetime of an earned receipt
    },
    # 3.5, D-018: node roles are a property of the machine, not of a model
    # task (those are ``roles`` below). WP4a advertises only what it can run:
    # a shared model at or above the threshold is ``large_model``; a shared
    # model the user marks here is a ``reasoner`` (used with think: true).
    # ``search``/``corpus`` keys are deliberately absent until WP4b.
    "node_roles": {
        # 7 B is the smallest widely available class that is reliably better
        # than the 1–3 B SLMs this swarm mostly runs, and fits an 8 GB GPU.
        "large_model_min_b": 7.0,
        "reasoner_models": [],        # model tags the user marks as reasoning
        # 3.5, D-018 (WP4b): executors, both off until the owner opts in.
        "search": {"enabled": False},
        "corpus": {
            "project_id": "",         # one local project/collection, default none
            "circle_ids": [],         # circles allowed to retrieve from it
            "display_name": "",       # what admitted peers may see (<= 40 chars)
        },
    },
    "privacy": {
        "tier": "LOCAL",              # GLOBAL | TRUSTED | LOCAL
        "manual_tier": None,          # authoritative manual override, never downgraded
        "trusted_nodes": [],          # node_id whitelist for TRUSTED
        "trusted_networks": [],       # CIDR list (informational; LAN != trust)
        # 0.10.0b5: "manual" asks before every step that takes something out
        # of this computer; "automatic" takes them without asking. The two
        # settings that follow are the fine tuning of manual (supervision.py).
        "supervision": "manual",
        # 0.10.0b4: before a request goes to another person's computer the
        # app shows the exact text and waits for a yes, in every language.
        # Off = the owner accepts that whatever the word lists do not
        # recognise as personal leaves without being shown.
        "ask_before_sending": True,
        # 3.0.1: third-party model services (hosts outside this computer and
        # the user's own network) receive nothing unless listed here; passages
        # of the user's documents need the second switch as well.
        "third_party_models": [],
        "third_party_passages": False,
        # 3.4: hosts a tool may reach (TOOL_REMOTE). Empty = no remote tool
        # host is authorised; a tool on this computer (destination "local")
        # does not need an entry.
        "tool_hosts": [],
        # Names looked up in public sources: "ask" before every lookup
        # (0.10.0b5), "personal" only when the question is about the user or
        # their documents (3.1 to 0.10.0b4), "always" = never ask.
        "public_lookup_consent": "ask",
    },
    # 3.1: projects are folders of their own; the app keeps where they are.
    "projects": {
        "items": [],                  # [{"id", "path"}]
        "active": "",                 # "" = personal (no project)
    },
    "lce": {
        "enabled": False,
        "level": "C0",                # C0..C4; v0.1 ships C0, prepares C1
        "sources_dirs": [],           # extra source folders
        # A request about the user ("mi carrera", "my papers") with C1 active is
        # answered on this device even in LAN/auto mode: the swarm would get the
        # request without the user's sources (no grounding) and with personal
        # details in it (privacy). The answer says why it stayed local.
        "keep_personal_local": True,
        "learning_enabled": False,    # I8: nothing trains without permission
        "capsules_enabled": False,
        # P2e: the local model adds English keywords to the retrieval query,
        # so a Spanish question reaches English sources (local only).
        "query_expansion": True,
        "expansion_model": "",        # "" = the default model (model.model_name)
        "retrieval_k": 6,            # P2e round 10a: 12/16 against 11 with 4
        # Hybrid retrieval: BM25 fused with vectors from model.embed_model
        # (local Ollama); falls back to BM25 alone if the model is missing.
        "dense_retrieval": True,
        # T15.2 (golden set, 14 Dec 2026), each off = 0.9.0b1:
        # a place the question names in Spanish matches passages that name it
        # in English ("Norteamérica" / "North America") in the topic filter
        "place_aliases": True,
        # the other-language step brings no new document when the question's
        # own search already found paragraphs in that language (0.9.0rc1:
        # off by default, no measured gain in the ablation of 19 Dec 2026)
        "other_language_strict": False,
        # a folder listed twice (personal sources and an extra folder) is read once
        "dedupe_roots": True,
        # passages of a document that ranked far below the best one (it only
        # filled the slots another file could not take) are left out
        # (0.9.0rc1: off by default, no measured gain in the ablation)
        "document_focus": False,
    },
    # T15.2 (golden set, December 2026): the user's documents and general
    # knowledge. Each switch off gives back 0.9.0b1.
    "grounding": {
        # what the passages do not say but is well-established general
        # knowledge (a family, a capital, whether an insect glows) is given,
        # marked «Fuera de tus fuentes:», instead of only "the sources do not
        # say it" (G10, G11 of the golden set)
        "general_knowledge": True,
        # an enumerated batch of general items (animals, capitals, categories)
        # with no word about documents gets no document passages (G21, G23)
        "general_batches": True,
        # a document label is removed from a sentence that says the documents
        # do not contain something ("[D1 p22] … no se menciona su categoría")
        "absence_labels": True,
        # 0.9.0b3 (golden set G07): an acronym of the user's documents that
        # they never expand is not defined from general knowledge.
        "own_terms": True,
    },
    # P2 prototype: public evidence for batch items (only item texts are sent
    # to the provider, only for PUBLIC requests). Off until the user enables it.
    # 3.2: grounded composition, one step at a time, each off until the open
    # development battery (bench/dev) shows it helps. F0 is 3.1.
    # 3.3: who does what. An empty model is the conversation's model; an empty
    # backend is the conversation's server. A role on another server follows
    # the same destinations policy as any model (privacy.third_party_models).
    #   writer        compositions with the user's sources
    #   search_terms  the short generation that writes search terms
    #   fusion        answers that join the user's sources with public evidence
    #   verifier      reserved for the claim verifier of the recipes
    #   embeddings    retrieval over the user's sources (C1), local or
    #                 OpenAI-compatible; Anthropic has no embeddings endpoint
    # Older settings still work: compose.model (writer), lce.expansion_model
    # (search_terms), evidence.fusion_model (fusion).  Empty embeddings role
    # keeps the app's previous embedder: model.embed_model on model.backend_url.
    "roles": {
        role: {"model": "", "think": None, "backend": "", "backend_url": "", "api_key": ""}
        for role in ("writer", "search_terms", "fusion", "verifier", "embeddings")
    },
    "compose": {
        "inventory": False,           # F1: requirements read by code and checked (meta.requirements)
        "checklist": True,            # F1: with inventory on, the requirements also go to the model
        "attach_citations": True,     # F2: labels added by code where a sentence's figures are in a passage
        "repair": False,              # F4: one rewrite when the length is out of range (needs inventory)
        "coverage": True,             # F3a: facts of the sources the composition leaves out, shown under it
        "scaffold": False,            # F3b: sections planned by code, each written from its facts, joined
        "gap_fill": True,             # F3c: the facts the draft left out, written as one closing paragraph
        "model": "",                  # a larger local model for compositions only (empty: the chat's model)
        "table_by_code": True,        # 3.3 recipe 2: tables built by code from validated values
        "verify": True,               # 3.3 recipe 3: labelled sentences checked against what they cite
        "verify_limit": 24,           # at most this many sentences go to the verifier model
        "conflicts_web": True,        # 3.3 recipe 3: results of an approved search that disagree with the documents
        "compare_by_code": True,      # 3.3 recipe 3: a comparison asked between a document and a public result, by code
        "web_missing_names": True,    # 3.3 recipe 3: each result says which asked names it does not mention
        "web_after_sources": True,    # 3.3 recipe 3: the approved search's results after the documents, by the question
    },
    "ollama": {
        "autostart": False,           # start ollama serve with these settings when Swarmbly starts
        "env": {},                    # Ollama settings (environment variables) the user changed
        "cleared": [],                # suggested settings the user turned off
        "extra_env": [],              # the user's own NAME=value lines
        "binary": "",                 # path to ollama; empty = found on PATH
    },
    "web": {
        # Online search (approved by the user each time). Results of trusted
        # sites are opened and read; "all" reads every result of an approved
        # search, "none" only shows titles and summaries.
        "read_pages": "trusted",
        "trusted_domains": None,      # None = the built-in list (web_reader.DEFAULT_TRUSTED)
        "max_pages": 4,               # pages read per answer
        "passages_per_page": 3,
        "timeout_s": 10.0,
        "budget_s": 45.0,             # all pages of one answer
        "max_bytes": 3000000,
        "respect_robots": True,
        "web_results": 8,             # SearXNG results looked at
        "openalex": True,             # papers of every field, with abstracts
        "europepmc": True,            # life-science papers; open-access ones in full
        "species_check": True,        # scientific names of an answer checked in GBIF
        "species_query": True,        # "10 CR amphibians of the Andes": the list from GBIF
        # T15.2 (golden set, 14 Dec 2026): answers built from an approved search
        "cite_retry": True,           # no [W…] label: regenerate once with the rule next to the question
        "cite_by_code": True,         # still none: label sentences that clearly rest on one result
        "no_search_advice": True,     # no «busca en línea / fuentes oficiales» after the search
        "category_rows": "drop",      # table rows whose GBIF IUCN category is not the one asked: drop | mark | off
        # JavaScript engine for pages that are empty without one: "auto"
        # (Obscura if installed, else this computer's Chrome), "obscura",
        # "chrome" or "off".
        "js_engine": "auto",
        "obscura_binary": "",
    },
    "evidence": {
        # On by default since P2e round 12: with operation-aware lookups,
        # Wikidata and subject resolution it fixed what the models lacked and
        # no longer worsened what they knew. Only item texts or entity names
        # are sent, never the request; nothing for SENSITIVE requests.
        "enabled": True,
        "provider": "wikipedia",
        "timeout_s": 4.0,
        "max_chars": 220,
        "max_items": 24,
        # P2d: topic/focus of the batch operation guide the lookup and the
        # snippet; translation batches are skipped. False = P2a/P2c behaviour.
        "operation_aware": True,
        # P2e: answers made on this device may also get public evidence; only
        # entity names (from the question, or scientific names in the local
        # passages) are sent, never the question or a passage.
        "local_answers": True,
        "local_max_entities": 3,
        # 0.9.0b3 (golden set G23): an enumerated batch gets one name per item
        # (up to max_items), not local_max_entities.
        "batch_entities": True,
        "local_lang": "en",
        # P2e: model that writes the answers fusing local sources and public
        # evidence ("" = the conversation's model).
        "fusion_model": "",
        # Providers asked, in this order of trust: wikidata (structured facts),
        # wikipedia (prose), pubmed (abstracts), web (SearXNG or Google CSE,
        # only with the URL or the key below).
        "providers": ["wikidata", "wikipedia", "pubmed"],
        "searxng_url": "",
        # Set by the in-app SearXNG installer: "docker" or "native" (it then
        # starts and stops with the app); "" = not managed by the app.
        "searxng_managed": "",
        "google_cse_key": "",
        "google_cse_cx": "",
    },
    "permissions": {
        "lan_discovery": None,        # None = not asked yet; True/False = answer
        "internet": None,
        "model_downloads": None,
        "asked_at": None,
    },
    "results": {
        "auto_report": False,         # generate a report for each distributed request
        "export_dir": None,
        "export_format": "markdown",  # markdown | json | html
        "keep_stats": True,
        "report_detail": "standard",  # minimal | standard | full
    },
    "profile": "automatic",           # automatic | custom | advanced
}

_SENTINEL = object()


def _deep_merge(base: dict, update: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in update.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _anthropic_default_url(data: dict[str, Any]) -> None:
    """An Anthropic model with no address uses its public API, never Ollama."""
    model = data.get("model") or {}
    if model.get("backend") == "anthropic" \
            and not str(model.get("backend_url") or "").strip():
        model["backend_url"] = ANTHROPIC_DEFAULT_URL


class Config:
    """Thread-safe JSON config with defaults and deep-merge updates."""

    def __init__(self, dirs: DataDirs):
        self._dirs = dirs
        self._lock = threading.Lock()
        self._data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self) -> None:
        path = self._dirs.config_path()
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    raise ValueError("config root is not an object")
                # 3.5 migration: a file written by an older release keeps the
                # 3.4 LAN admission until the user explicitly opts into circles.
                # New installs (no file) keep the circle-only default.
                has_circle_mode = isinstance(raw.get("circle"), dict) \
                    and "admission_mode" in raw["circle"]
                with self._lock:
                    self._data = _deep_merge(DEFAULTS, raw)
                    _anthropic_default_url(self._data)
                if not has_circle_mode:
                    with self._lock:
                        self._data["circle"]["admission_mode"] = "own_devices"
                        self._data["circle"]["notice_pending"] = True
                    self.save()
            except (json.JSONDecodeError, OSError, ValueError, AttributeError) as exc:
                # corrupt file -> defaults (circle-only, the safe default)
                path.rename(path.with_suffix(".json.bak"))
                self.save()
                with self._lock:
                    self._data = copy.deepcopy(DEFAULTS)
                self._last_error = str(exc)

    def save(self) -> None:
        self._dirs.ensure()
        with self._lock:
            payload = json.dumps(self._data, indent=2, ensure_ascii=False)
            self._dirs.config_path().write_text(payload, encoding="utf-8")

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            node: Any = self._data
            for part in key.split("."):
                if not isinstance(node, dict) or part not in node:
                    return default
                node = node[part]
            return copy.deepcopy(node)

    def all(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def update(self, changes: dict[str, Any], save: bool = True) -> dict[str, Any]:
        """Deep-merge ``changes`` (dot keys or nested dicts) and persist."""
        nested: dict[str, Any] = {}
        for key, value in changes.items():
            # "roles.writer.model" nests all the way (3.3); a nested dict given
            # under a dot key is merged as it is
            parts = key.split(".")
            node = nested
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            if isinstance(value, dict) and isinstance(node.get(parts[-1]), dict):
                node[parts[-1]] = _deep_merge(node[parts[-1]], value)
            else:
                node[parts[-1]] = value
        with self._lock:
            self._data = _deep_merge(self._data, nested)
            _anthropic_default_url(self._data)
            merged = copy.deepcopy(self._data)
        if save:
            self.save()
        return merged

    def reset(self, section: str | None = None) -> None:
        with self._lock:
            if section is None:
                self._data = copy.deepcopy(DEFAULTS)
            elif section in DEFAULTS and isinstance(DEFAULTS[section], dict):
                self._data[section] = copy.deepcopy(DEFAULTS[section])
        self.save()


# ---------------------------------------------------------------------------
# Validation of changes coming from the UI / API
# ---------------------------------------------------------------------------

class ConfigError(ValueError):
    pass


_ENUMS = {
    "language": {"en", "es"},
    "theme": {"dark", "light"},
    "profile": {"automatic", "custom", "advanced"},
    "model.backend": {"auto", "ollama", "openai_compat", "anthropic"},
    **{f"roles.{r}.backend": {"", "ollama", "openai_compat", "anthropic"}
       for r in ("writer", "search_terms", "fusion", "verifier", "embeddings")},
    **{f"roles.{r}.think": {None, True, False}
       for r in ("writer", "search_terms", "fusion", "verifier", "embeddings")},
    "model.embedder": {"hash", "server"},
    "swarm.mode": {"local", "lan", "internet", "auto"},
    "circle.admission_mode": {"circle", "own_devices"},
    "privacy.tier": {"GLOBAL", "TRUSTED", "LOCAL"},
    "privacy.manual_tier": {None, "GLOBAL", "TRUSTED", "LOCAL"},
    "privacy.public_lookup_consent": {"ask", "personal", "always"},
    "privacy.supervision": {"manual", "automatic"},
    "lce.level": {"C0", "C1", "C2", "C3", "C4"},
    "evidence.local_lang": {"es", "en", "pt", "fr"},
    "evidence.searxng_managed": {"", "docker", "native"},
    "web.read_pages": {"trusted", "all", "none"},
    "web.category_rows": {"drop", "mark", "off"},
    "web.js_engine": {"auto", "obscura", "chrome", "off"},
    "results.export_format": {"markdown", "json", "html"},
    "results.report_detail": {"minimal", "standard", "full"},
}
_RANGES = {
    "model.max_tokens": (16, 32768),
    "model.context_min": (2048, 262144),
    "model.context_max": (2048, 262144),
    "model.think_budget": (512, 65536),
    "model.max_tokens_per_fragment": (16, 8192),
    "model.temperature": (0.0, 2.0),
    "model.local_parallel": (1, 4),
    "swarm.k_min": (1, 8),
    "swarm.k_max": (1, 8),
    "swarm.n_fragments_max": (2, 16),
    "swarm.max_concurrency": (1, 64),
    "swarm.timeout_ms": (1000, 600000),
    "swarm.hedge_fallback_ms": (200, 600000),
    "swarm.max_retries": (0, 8),
    "swarm.worker_max_concurrent": (1, 16),
    "swarm.worker_max_tokens_per_task": (16, 8192),
    "swarm.worker_max_task_seconds": (5, 3600),
    "swarm.p2p_port": (1024, 65535),
    "swarm.tau_sem": (0.0, 1.0),
    "swarm.discovery_ttl_s": (30, 86400),
    "swarm.composer_min_words": (50, 20000),
    "swarm.composer_max_sections": (3, 12),
    "swarm.composer_length_factor": (0.3, 1.5),
    "swarm.min_model_params_b": (0.0, 100.0),
    "node_roles.large_model_min_b": (0.1, 10000.0),
    "swarm.min_items_per_fragment": (1, 50),
    "circle.manifest_ttl_days": (1, 365),
    "circle.invitation_ttl_s": (300, 2592000),
    "credits.receipt_ttl_days": (1, 365),
    "updates.check_interval_h": (1, 168),
    "evidence.timeout_s": (0.5, 30.0),
    "web.max_pages": (1, 10),
    "web.passages_per_page": (1, 8),
    "web.timeout_s": (2.0, 60.0),
    "web.budget_s": (5.0, 300.0),
    "web.max_bytes": (100000, 20000000),
    "web.web_results": (1, 20),
    "evidence.max_chars": (60, 1000),
    "evidence.max_items": (1, 100),
    "evidence.local_max_entities": (1, 6),
    "lce.retrieval_k": (1, 10),
    "log_retention_days": (1, 3650),
    "recipes.list_max_items": (1, 2000),
    "recipes.code_max_files": (1, 20),
    "recipes.code_max_script_chars": (1000, 100000),
    "recipes.code_max_corrections": (0, 5),
    "recipes.code_max_sample_rows": (1, 20),
    # D-011: the ceiling is the decision (8 steps); Settings may lower it.
    "tools.agent.max_steps": (1, 8),
    "tools.agent.max_tool_calls": (1, 8),
    "tools.agent.max_observation_chars": (500, 8000),
    "recipes.code_max_file_bytes": (1, 8 * 1024 ** 3),
}
# Never changeable from the browser: binding the admin API elsewhere is a
# security decision made on the command line, by the machine's owner.
_LOCKED_PREFIXES = ("api.",)
_HOST_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def _normalise_host(value: Any, key: str) -> str:
    """One host from ``privacy.tool_hosts``: a bare host or any URL."""
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} items must be non-empty host names")
    text = value.strip()
    try:
        return str(ipaddress.ip_address(text.strip("[]"))).lower()
    except ValueError:
        pass
    try:
        parsed = urlsplit(text if "://" in text else f"//{text}")
    except ValueError as exc:
        raise ConfigError(f"{key}: {value!r} is not a valid host name") from exc
    host = (parsed.hostname or "").strip().lower().strip(".")
    if not host:
        raise ConfigError(f"{key}: {value!r} has no host")
    try:
        return str(ipaddress.ip_address(host)).lower()
    except ValueError:
        pass
    if len(host) > 253 or any(not _HOST_LABEL.fullmatch(part) for part in host.split(".")):
        raise ConfigError(f"{key}: {value!r} is not a valid host name")
    return host


def _flatten(prefix: str, value: Any, out: dict[str, Any]) -> None:
    if isinstance(value, dict) and value and prefix.split(".")[0] in DEFAULTS \
            and not _is_leaf_dict(prefix):
        for key, sub in value.items():
            _flatten(f"{prefix}.{key}" if prefix else key, sub, out)
    else:
        out[prefix] = value


def _is_leaf_dict(key: str) -> bool:
    node: Any = DEFAULTS
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return not isinstance(node, dict)


def validate_changes(changes: dict[str, Any]) -> dict[str, Any]:
    """Return flattened, validated changes or raise ConfigError."""
    flat: dict[str, Any] = {}
    for key, value in changes.items():
        _flatten(key, value, flat)
    for key, value in flat.items():
        if key.startswith(_LOCKED_PREFIXES):
            raise ConfigError(f"{key} can only be changed from the command line")
        if key.startswith("projects."):
            raise ConfigError("projects are opened, created and switched with /api/projects")
        node: Any = DEFAULTS
        parts = key.split(".")
        for part in parts[:-1]:
            if not isinstance(node, dict) or part not in node:
                raise ConfigError(f"unknown setting {key!r}")
            node = node[part]
        if not isinstance(node, dict) or parts[-1] not in node:
            raise ConfigError(f"unknown setting {key!r}")
        default = node[parts[-1]]
        if key == "roles.embeddings.backend" and value == "anthropic":
            raise ConfigError(
                "Anthropic has no embeddings endpoint; choose Ollama or an "
                "OpenAI-compatible server for the embeddings role.")
        if key in _ENUMS and value not in _ENUMS[key]:
            raise ConfigError(f"{key} must be one of {sorted(map(str, _ENUMS[key]))}")
        if key in _RANGES:
            lo, hi = _RANGES[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not lo <= value <= hi:
                raise ConfigError(f"{key} must be a number in [{lo}, {hi}]")
        elif isinstance(default, bool) and not isinstance(value, bool):
            raise ConfigError(f"{key} must be true or false")
        elif isinstance(default, list) and not isinstance(value, list):
            raise ConfigError(f"{key} must be a list")
        if key == "evidence.providers" and not set(value) <= _PROVIDERS:
            raise ConfigError(f"{key} items must be among {sorted(_PROVIDERS)}")
        if key == "web.trusted_domains":
            if value is not None:
                if not isinstance(value, list):
                    raise ConfigError(f"{key} must be a list of sites or null")
                from .web_reader import clean_rules
                flat[key] = clean_rules([str(v) for v in value])[:500]
        if key == "web.obscura_binary":
            text = str(value or "").strip()
            if text and (len(text) > 1024 or not os.path.basename(text).lower().startswith("obscura")):
                raise ConfigError(f"{key} must be the path of the obscura program")
            flat[key] = text
        if key == "privacy.tool_hosts":
            flat[key] = sorted({_normalise_host(h, key) for h in value})
        if key == "updates.api_url":
            from .updates import UpdateError, safe_public_url
            try:
                flat[key] = safe_public_url(value)
            except UpdateError as exc:
                raise ConfigError(f"updates.api_url: {exc.detail}") from exc
        if key == "updates.dismissed_version":
            text = str(value or "").strip()
            if len(text) > 64 or any(ord(ch) < 32 or ord(ch) == 127
                                     for ch in text):
                raise ConfigError(
                    "updates.dismissed_version must be at most 64 printable "
                    "characters")
            flat[key] = text
        if key == "circle.default_relay":
            text = str(value or "").strip()
            if len(text) > 512 or any(ord(ch) < 32 or ord(ch) == 127
                                      for ch in text):
                raise ConfigError(
                    "circle.default_relay must be host:port#sha256=<pin>")
            flat[key] = text
        if key == "circle.node_name":
            text = str(value or "").strip()
            if len(text) > 64 or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
                raise ConfigError(
                    "circle.node_name must be at most 64 printable characters")
            flat[key] = text
        if key == "node_roles.reasoner_models":
            cleaned: list[str] = []
            for name in value:
                if not isinstance(name, str) or not name.strip() or len(name) > 96 \
                        or any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
                    raise ConfigError(
                        "node_roles.reasoner_models items must be model tags of "
                        "at most 96 printable characters")
                if name not in cleaned:
                    cleaned.append(name)
            flat[key] = cleaned
        if key == "node_roles.corpus.project_id":
            text = str(value or "").strip()
            if len(text) > 64 or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
                raise ConfigError(
                    "node_roles.corpus.project_id must be a project id of at "
                    "most 64 printable characters")
            flat[key] = text
        if key == "node_roles.corpus.display_name":
            text = str(value or "").strip()
            from .node_roles import valid_corpus_name
            if text and not valid_corpus_name(text):
                raise ConfigError(
                    "node_roles.corpus.display_name must be a display name of at "
                    "most 40 characters (letters, digits, spaces and . & ' ( ) + -)")
            flat[key] = text
        if key == "node_roles.corpus.circle_ids":
            cleaned_ids: list[str] = []
            for circle_id in value:
                if not isinstance(circle_id, str) or not circle_id \
                        or len(circle_id) > 64 \
                        or any(ord(ch) < 32 or ord(ch) == 127 for ch in circle_id):
                    raise ConfigError(
                        "node_roles.corpus.circle_ids items must be circle ids")
                if circle_id not in cleaned_ids:
                    cleaned_ids.append(circle_id)
            flat[key] = cleaned_ids
    if flat.get("model.backend") == "anthropic" \
            and not str(flat.get("model.backend_url") or "").strip():
        flat["model.backend_url"] = ANTHROPIC_DEFAULT_URL
    return flat


_PROVIDERS = frozenset({"wikidata", "wikipedia", "pubmed", "web"})
