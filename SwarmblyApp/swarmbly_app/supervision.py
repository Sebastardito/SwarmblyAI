"""Automatic or manual: one choice for every question the app would ask.

*Manual* asks before each step that takes something out of this computer: the
parts of a request sent to other people's computers (with their exact text),
the names looked up in public sources and the query of an online search.
*Automatic* takes those steps without asking, to reach the best supported
answer it can, and the answer's receipt says what left.

Two things hold in both modes:

- what the word lists recognise as personal or sensitive is not sent. They
  miss most personal text (LIMITATIONS 55), so in automatic the person accepts
  that some of it may leave;
- what changes something, or acts for the person, still asks: tools (D-011),
  code, saving to memory, downloads and permissions.

``privacy.ask_before_sending`` and ``privacy.public_lookup_consent`` are the
fine settings of manual; automatic does not read them.
"""

from __future__ import annotations

from typing import Any

MANUAL, AUTOMATIC = "manual", "automatic"
MODES = (MANUAL, AUTOMATIC)


def mode(cfg: dict[str, Any], chosen: str = "") -> str:
    """The mode of one request: chosen with the message, else the setting."""
    if chosen in MODES:
        return chosen
    value = str((cfg.get("privacy") or {}).get("supervision") or MANUAL)
    return value if value in MODES else MANUAL


def asks_lookup(cfg: dict[str, Any], *, personal: bool) -> bool:
    """Whether manual asks before looking names up in public sources."""
    fine = str((cfg.get("privacy") or {}).get("public_lookup_consent") or "ask")
    return fine == "ask" or (fine == "personal" and personal)
