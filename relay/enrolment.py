# SPDX-License-Identifier: AGPL-3.0-only
"""One-time operator enrolment codes for the circle relay.

The operator issues a code for the first signed manifest of a new circle.
Only a SHA-256 hash of the code is stored, in a small JSON state file next to
the manifests (or wherever ``--state`` points).  The plaintext code is printed
once by :mod:`relay.admin` and is never written to disk.

A code record looks like::

    {"id": "8f3a1c2b90", "label": "Beta circle",
     "hash": "sha256:...", "created_at": "...Z", "expires_at": "...Z",
     "max_members": 20, "used_at": null, "used_by": null,
     "circle_id": null, "revoked_at": null}

The store is deliberately stdlib-only and safe for one relay process plus the
operator's CLI: writes take a sibling lock file where ``fcntl`` is available
and always use a same-directory atomic replace.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator

try:  # POSIX; the relay is normally hosted on Linux.
    import fcntl
except ImportError:  # pragma: no cover - Windows operator workstation
    fcntl = None  # type: ignore[assignment]

CODE_PREFIX = "swe1_"
STATE_VERSION = 1
DEFAULT_TTL = dt.timedelta(hours=72)
STATE_FILENAME = "operator-state.json"
_ID_RE = re.compile(r"^[0-9a-f]{10,32}$")
_TTL_RE = re.compile(r"^\s*(\d+)\s*([smhdw])\s*$", re.IGNORECASE)


class EnrolmentError(RuntimeError):
    """The state file is missing, corrupt or the request is invalid."""


def new_code() -> tuple[str, str]:
    """Return ``(code, id)``; the secret is 256 bits of OS randomness."""
    code_id = secrets.token_hex(5)
    secret = secrets.token_urlsafe(32)
    return f"{CODE_PREFIX}{code_id}_{secret}", code_id


def code_hash(code: str) -> str:
    """Hash as stored on disk; never keep the plaintext code."""
    return "sha256:" + hashlib.sha256(str(code).strip().encode("utf-8")).hexdigest()


def parse_ttl(value: str | int | float | dt.timedelta | None) -> dt.timedelta:
    """Parse ``72h``, ``30m``, ``7d``, ``1w`` or ``3600s`` (default 72 h)."""
    if value is None or value == "":
        return DEFAULT_TTL
    if isinstance(value, dt.timedelta):
        if value <= dt.timedelta(0):
            raise EnrolmentError("ttl must be positive")
        return value
    if isinstance(value, (int, float)):
        if value <= 0:
            raise EnrolmentError("ttl must be positive")
        return dt.timedelta(seconds=float(value))
    text = str(value).strip()
    if text.isdigit():
        amount = int(text)
        if amount <= 0:
            raise EnrolmentError("ttl must be positive")
        return dt.timedelta(seconds=amount)
    match = _TTL_RE.match(text)
    if not match:
        raise EnrolmentError(
            "ttl must be a number followed by s, m, h, d or w (for example 72h)")
    amount = int(match.group(1))
    if amount <= 0:
        raise EnrolmentError("ttl must be positive")
    unit = match.group(2).lower()
    seconds = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]
    return dt.timedelta(seconds=amount * seconds)


def _iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z")


def _parse_time(value: Any) -> dt.datetime | None:
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


@dataclass(frozen=True)
class EnrolmentCode:
    id: str
    label: str
    hash: str
    created_at: dt.datetime
    expires_at: dt.datetime
    max_members: int | None = None
    used_at: dt.datetime | None = None
    used_by: str = ""
    circle_id: str = ""
    revoked_at: dt.datetime | None = None

    def status(self, now: dt.datetime | None = None) -> str:
        current = now or dt.datetime.now(dt.timezone.utc)
        if self.revoked_at is not None:
            return "revoked"
        if self.used_at is not None:
            return "used"
        if current >= self.expires_at:
            return "expired"
        return "unused"

    def active(self, now: dt.datetime | None = None) -> bool:
        return self.status(now) == "unused"

    def matches(self, code: str) -> bool:
        return hmac.compare_digest(self.hash, code_hash(code))

    def public(self, now: dt.datetime | None = None) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "created_at": _iso(self.created_at),
            "expires_at": _iso(self.expires_at),
            "max_members": self.max_members,
            "status": self.status(now),
            "used_at": _iso(self.used_at) if self.used_at else None,
            "used_by": self.used_by[:12],
            "circle_id": self.circle_id[:12],
            "revoked_at": _iso(self.revoked_at) if self.revoked_at else None,
        }

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "hash": self.hash,
            "created_at": _iso(self.created_at),
            "expires_at": _iso(self.expires_at),
            "max_members": self.max_members,
            "used_at": _iso(self.used_at) if self.used_at else None,
            "used_by": self.used_by or None,
            "circle_id": self.circle_id or None,
            "revoked_at": _iso(self.revoked_at) if self.revoked_at else None,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "EnrolmentCode":
        if not isinstance(data, dict):
            raise EnrolmentError("an enrolment record must be an object")
        code_id = str(data.get("id") or "")
        if not _ID_RE.match(code_id):
            raise EnrolmentError("invalid enrolment code id")
        digest = str(data.get("hash") or "")
        if not digest.startswith("sha256:") or len(digest) != len("sha256:") + 64:
            raise EnrolmentError("invalid enrolment code hash")
        created = _parse_time(data.get("created_at"))
        expires = _parse_time(data.get("expires_at"))
        if created is None or expires is None:
            raise EnrolmentError("invalid enrolment code timestamps")
        max_members = data.get("max_members")
        if max_members is not None:
            try:
                max_members = int(max_members)
            except (TypeError, ValueError) as exc:
                raise EnrolmentError("invalid max_members") from exc
            if max_members < 1:
                raise EnrolmentError("max_members must be positive")
        return cls(
            id=code_id,
            label=str(data.get("label") or "")[:120],
            hash=digest,
            created_at=created,
            expires_at=expires,
            max_members=max_members,
            used_at=_parse_time(data.get("used_at")),
            used_by=str(data.get("used_by") or ""),
            circle_id=str(data.get("circle_id") or ""),
            revoked_at=_parse_time(data.get("revoked_at")),
        )


def default_state_path(manifests: tuple[str | Path, ...] | list[str | Path]) -> Path | None:
    """The state file next to the first manifest file or directory."""
    for entry in manifests:
        path = Path(entry)
        if path.is_dir() or not path.suffix:
            return path / STATE_FILENAME
        return path.parent / STATE_FILENAME
    return None


class EnrolmentStore:
    """The operator's code state, reloaded when the file changes."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._records: list[EnrolmentCode] | None = None
        self._stamp: tuple[int, int] | None = None

    # -- storage -----------------------------------------------------------
    def _lock_path(self) -> Path:
        return self.path.with_name(self.path.name + ".lock")

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = os.open(self._lock_path(), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if fcntl is not None:
                fcntl.flock(handle, fcntl.LOCK_EX)
            yield
        finally:
            if fcntl is not None:
                with contextlib.suppress(OSError):
                    fcntl.flock(handle, fcntl.LOCK_UN)
            os.close(handle)

    def _stamp_now(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size

    def _read(self) -> list[EnrolmentCode]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise EnrolmentError(f"cannot read {self.path}: {exc}") from exc
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise EnrolmentError(f"{self.path} is not valid JSON") from exc
        if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
            raise EnrolmentError(
                f"{self.path} is not an operator state file (version {STATE_VERSION})")
        codes = data.get("codes")
        if not isinstance(codes, list):
            raise EnrolmentError(f"{self.path} has no codes list")
        return [EnrolmentCode.from_json(item) for item in codes]

    def load(self, *, force: bool = False) -> list[EnrolmentCode]:
        stamp = self._stamp_now()
        if not force and self._records is not None and stamp == self._stamp:
            return list(self._records)
        records = self._read()
        self._records = records
        self._stamp = stamp
        return list(records)

    def _save_locked(self, records: list[EnrolmentCode]) -> None:
        parent = self.path.parent
        parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": STATE_VERSION,
            "codes": [record.to_json() for record in records],
        }
        try:
            mode = self.path.stat().st_mode & 0o777
        except OSError:
            mode = 0o600
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=str(parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_name, mode & 0o600 or 0o600)
            os.replace(temp_name, self.path)
        except Exception:
            with contextlib.suppress(OSError):
                os.unlink(temp_name)
            raise
        with contextlib.suppress(OSError):
            dir_fd = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        self._records = list(records)
        self._stamp = self._stamp_now()

    # -- operator operations ----------------------------------------------
    def issue(self, *, label: str, ttl: str | int | float | dt.timedelta | None = None,
              max_members: int | None = None,
              now: dt.datetime | None = None) -> tuple[str, EnrolmentCode]:
        label = " ".join(str(label or "").split())
        if not label:
            raise EnrolmentError("a label is required")
        if len(label) > 120:
            raise EnrolmentError("the label must be at most 120 characters")
        if max_members is not None:
            try:
                max_members = int(max_members)
            except (TypeError, ValueError) as exc:
                raise EnrolmentError("max-members must be an integer") from exc
            if max_members < 1:
                raise EnrolmentError("max-members must be positive")
        created = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
        code, code_id = new_code()
        record = EnrolmentCode(
            id=code_id, label=label, hash=code_hash(code),
            created_at=created, expires_at=created + parse_ttl(ttl),
            max_members=max_members)
        with self._locked():
            records = self.load(force=True)
            records.append(record)
            self._save_locked(records)
        return code, record

    def find(self, code: str) -> EnrolmentCode | None:
        """Look a plaintext code up by its stored hash (constant time)."""
        text = str(code or "").strip()
        if not text or len(text) > 256:
            return None
        try:
            records = self.load()
        except EnrolmentError:
            return None
        for record in records:
            if record.matches(text):
                return record
        return None

    def get(self, code_id: str) -> EnrolmentCode | None:
        code_id = str(code_id or "")
        if not _ID_RE.match(code_id):
            return None
        try:
            for record in self.load():
                if hmac.compare_digest(record.id, code_id):
                    return record
        except EnrolmentError:
            return None
        return None

    def list(self) -> list[EnrolmentCode]:
        return self.load()

    def revoke(self, code_id: str,
               now: dt.datetime | None = None) -> EnrolmentCode | None:
        current = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
        with self._locked():
            records = self.load(force=True)
            for index, record in enumerate(records):
                if hmac.compare_digest(record.id, str(code_id or "")):
                    if record.revoked_at is not None:
                        return record
                    revoked = replace(record, revoked_at=current)
                    records[index] = revoked
                    self._save_locked(records)
                    return revoked
        return None

    def mark_used(self, code_id: str, *, circle_id: str, node_id: str,
                  now: dt.datetime | None = None) -> EnrolmentCode | None:
        """Consume a code once; ``None`` when it was not active."""
        current = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
        with self._locked():
            records = self.load(force=True)
            for index, record in enumerate(records):
                if not hmac.compare_digest(record.id, str(code_id or "")):
                    continue
                if not record.active(current):
                    return None
                used = replace(record, used_at=current, used_by=node_id,
                               circle_id=circle_id)
                records[index] = used
                self._save_locked(records)
                return used
        return None

    def release(self, code_id: str) -> None:
        """Undo :meth:`mark_used` when persisting the manifest failed."""
        with self._locked():
            records = self.load(force=True)
            for index, record in enumerate(records):
                if hmac.compare_digest(record.id, str(code_id or "")):
                    records[index] = replace(
                        record, used_at=None, used_by="", circle_id="")
                    self._save_locked(records)
                    return


def state_file_for(manifests: tuple[str | Path, ...] | list[str | Path]) -> Path | None:
    return default_state_path(manifests)
