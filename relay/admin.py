# SPDX-License-Identifier: AGPL-3.0-only
"""Operator CLI for the circle relay's one-time enrolment codes.

Examples::

    # State defaults to operator-state.json next to the first --manifest.
    python -m relay.admin --manifest /etc/swarmbly-relay/circles \
        issue-code --label "Familia" --ttl 72h --max-members 20

    python -m relay.admin --state /etc/swarmbly-relay/state/operator-state.json list
    python -m relay.admin --state ... revoke 8f3a1c2b90

``issue-code`` prints the plaintext code exactly once; the state file stores
only its SHA-256 hash.  The relay must be started with the same ``--state``
file (or a manifest directory, from which the default is derived).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .enrolment import EnrolmentError, EnrolmentStore, default_state_path


def _add_state_arguments(parser: argparse.ArgumentParser,
                         *, suppress_default: bool) -> None:
    default: Any = argparse.SUPPRESS if suppress_default else None
    parser.add_argument(
        "--state", type=Path, default=default,
        help=("operator state JSON (default: operator-state.json next to the "
              "first --manifest, or ./operator-state.json)"))
    parser.add_argument(
        "--manifest", action="append", default=default, metavar="PATH",
        help="manifest file or directory used to derive --state (repeatable)")
    parser.add_argument("--json", action="store_true", default=default,
                        help="print JSON instead of a human summary")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m relay.admin",
        description="Manage one-time relay enrolment codes (AGPL-3.0-only)")
    _add_state_arguments(parser, suppress_default=False)
    sub = parser.add_subparsers(dest="command", required=True)

    issue = sub.add_parser("issue-code", help="issue one one-time code")
    _add_state_arguments(issue, suppress_default=True)
    issue.add_argument("--label", required=True,
                       help="circle label shown to the operator (not sent to the relay)")
    issue.add_argument("--ttl", default="72h",
                       help="validity, e.g. 72h, 7d or 30m (default 72h)")
    issue.add_argument("--max-members", type=int, default=None,
                       help="largest member list the first manifest may contain")

    listing = sub.add_parser("list", help="list codes and their status")
    _add_state_arguments(listing, suppress_default=True)

    revoke = sub.add_parser("revoke", help="revoke an unused or used code")
    _add_state_arguments(revoke, suppress_default=True)
    revoke.add_argument("code_id", help="code id printed by issue-code/list")
    return parser


def _resolve_state(args: argparse.Namespace) -> Path:
    if getattr(args, "state", None):
        return Path(args.state)
    manifests = getattr(args, "manifest", None) or []
    derived = default_state_path([Path(item) for item in manifests])
    if derived is not None:
        return derived
    return Path.cwd() / "operator-state.json"


def _human_status(record: Any) -> str:
    return record.status()


def _print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))


def _issue(args: argparse.Namespace) -> int:
    store = EnrolmentStore(_resolve_state(args))
    try:
        code, record = store.issue(label=args.label, ttl=args.ttl,
                                   max_members=args.max_members)
    except EnrolmentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    payload = record.public()
    payload["code"] = code
    if args.json:
        _print_json(payload)
        return 0
    print("Enrolment code issued (shown once; only its SHA-256 hash is stored).")
    print(f"  id:          {record.id}")
    print(f"  label:       {record.label}")
    print(f"  expires:     {record.public()['expires_at']}")
    if record.max_members is not None:
        print(f"  max members: {record.max_members}")
    print()
    print(code)
    print()
    print("Give this code to the circle owner together with the relay address "
          "and pin.")
    return 0


def _list(args: argparse.Namespace) -> int:
    store = EnrolmentStore(_resolve_state(args))
    try:
        records = store.list()
    except EnrolmentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        _print_json([record.public() for record in records])
        return 0
    if not records:
        print("No enrolment codes.")
        return 0
    header = f"{'ID':<12} {'STATUS':<8} {'EXPIRES':<20} {'MAX':>5}  LABEL"
    print(header)
    print("-" * len(header))
    for record in records:
        public = record.public()
        print(f"{record.id:<12} {_human_status(record):<8} "
              f"{public['expires_at'] or '-':<20} "
              f"{record.max_members if record.max_members is not None else '-':>5}  "
              f"{record.label}")
    return 0


def _revoke(args: argparse.Namespace) -> int:
    store = EnrolmentStore(_resolve_state(args))
    try:
        record = store.revoke(args.code_id)
    except EnrolmentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if record is None:
        print(f"error: no enrolment code with id {args.code_id}", file=sys.stderr)
        return 1
    if args.json:
        _print_json(record.public())
    else:
        print(f"revoked {record.id} ({record.label}); status={record.status()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "issue-code":
        return _issue(args)
    if args.command == "list":
        return _list(args)
    if args.command == "revoke":
        return _revoke(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
