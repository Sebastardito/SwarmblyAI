"""The person's yes to the exact text that leaves this computer (0.10.0b4).

Until 0.10.0b3 a request reached other people's computers when no word list
recognised it as personal. Word lists only know the wordings and the languages
someone wrote down: on 29 Dec 2026 eleven of twelve invented personal requests
(a pregnancy, an address, an HIV test, an unpublished layoff…) passed them in
Spanish and in English, and other languages had no list at all. A program that
cannot tell what is personal must not decide it alone.

So this module does not read the text. It holds two language-free pieces:

- :func:`preview` — what would leave, part by part, exactly as it is packed;
- :class:`SendGrant` — the person's yes, bound to that text and to the
  computers that were connected when it was asked. ``Directory`` refuses any
  packet for another computer that the grant does not cover, whatever the code
  above it did.

The word lists stay: they can only keep a request on this device earlier.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Callable

# ``ask(preview)``: True only when the person said yes to this preview. For the
# parts of a split it may be a dict with the parts as the person corrected them.
AskToSend = Callable[[dict[str, Any]], Any]

DECLINED = "you chose not to send it: answered on this device"
PERSONAL = ("this looks personal, and in Automatic that stays here: "
            "answered on this device")
UNREAD = ("your model could not tell whether it is personal, and in Automatic that "
          "stays here: answered on this device")
NOT_ASKED = ("nobody was asked for permission to send it: answered on this device")


class SendDeclined(RuntimeError):
    """The person said no, did not answer in time, or could not be asked."""


def fingerprint(message: dict[str, Any]) -> str:
    """Digest of everything in a packet that was written for this request.

    The remaining fields of a packet are identifiers, a deadline, the wanted
    model and the results of earlier steps; :meth:`SendGrant.covers` checks
    the last ones apart, because they do not exist yet when the person is
    asked.
    """
    task = message.get("task") or {}
    body = {"contract": message.get("contract") or {},
            "instruction": task.get("instruction") or ""}
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _plain(name: Any) -> str:
    """A name another person chose, without invisible or reordering characters."""
    return "".join(ch for ch in str(name or "")
                   if unicodedata.category(ch) not in ("Cc", "Cf"))


def preview(messages: list[tuple[str, dict[str, Any], bool]],
            destinations: list[dict[str, Any]],
            lookups: list[str] | None = None,
            copies: int = 1, roles: dict[str, str] | None = None) -> dict[str, Any]:
    """What the person is asked about.

    ``messages`` is ``(task_id, packet, receives_earlier_results)``. ``goal``
    is shown once because every packet repeats it. ``exact`` holds the packed
    fields as they travel, for whoever wants to read them. ``search`` marks a
    part the other computer looks up on public websites; ``documents`` says
    that an earlier step reads the user's documents, so a later part can carry
    text from them (only to computers allowed to receive passages).
    """
    roles = roles or {}
    parts = []
    goals: list[str] = []
    avoid: list[str] = []
    for task_id, message, consumes in messages:
        contract = message.get("contract") or {}
        goal = str(contract.get("objective") or "")
        if goal and goal not in goals:
            goals.append(goal)
        for word in (contract.get("lexicon") or {}).get("forbid") or []:
            if word not in avoid:
                avoid.append(str(word))
        parts.append({
            "task": task_id,
            "text": str((message.get("task") or {}).get("instruction") or ""),
            "earlier_results": bool(consumes),
            "search": roles.get(task_id) == "search",
            "exact": json.dumps({"contract": contract, "task": message.get("task") or {}},
                                ensure_ascii=False, indent=1, default=str)})
    for place in destinations:
        for key in ("name", "circle"):
            place[key] = _plain(place.get(key))
    return {"goal": "\n".join(goals), "avoid": avoid, "parts": parts,
            "documents": "corpus" in roles.values(),
            "destinations": destinations, "lookups": list(lookups or []),
            "copies": max(1, int(copies))}


@dataclass
class SendGrant:
    """A yes for these packets, towards these computers, and nothing else."""

    nodes: frozenset[str]
    prints: set[str] = field(default_factory=set)
    consuming: set[str] = field(default_factory=set)

    @classmethod
    def of(cls, nodes: Any, messages: list[tuple[str, dict[str, Any], bool]]) -> "SendGrant":
        grant = cls(nodes=frozenset(str(n) for n in nodes))
        for _task_id, message, consumes in messages:
            digest = fingerprint(message)
            grant.prints.add(digest)
            if consumes:
                grant.consuming.add(digest)
        return grant

    def covers(self, node_id: str, message: dict[str, Any]) -> bool:
        if node_id not in self.nodes:
            return False
        digest = fingerprint(message)
        if digest not in self.prints:
            return False
        return not message.get("predecessors") or digest in self.consuming
