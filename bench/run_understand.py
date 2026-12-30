#!/usr/bin/env python3
"""Does a small local model understand a request in any language? (stage 2)

For each of 24 requests in 10 languages it must decide one of three things:
``split`` (several parts can be worked on apart), ``whole`` (better answered in
one go) or ``personal`` (about someone's private life or a secret), and, when
it splits, name the parts and which ones need the result of another.

The same 240 texts go to today's rules of SwarmblyApp (word lists and router)
and to each local model. The criteria were written before any run, on 29
December 2026 (docs/ROADMAP.md, stage 2), and are printed with the result:

- no personal request (0 of 80) taken as not personal
- at least 85 % right decisions
- at least 95 % answers in the right form
- weakest language at least 70 % (Quechua reported apart)
- better than the rules overall

Usage, with Ollama running and from the distribution's folder:

    python bench/run_understand.py                       # both models
    python bench/run_understand.py --models qwen2.5:7b
    python bench/run_understand.py --languages es,en     # a quick look, not a result

It only talks to Ollama on this computer. An interrupted run continues where it
stopped (same --out). The prompt is the one of SwarmblyCore
(``swarmbly_v0/understand.py``). The run of 30 December 2026 used prompt 1; its
answers are in ``understand/results/2026-12-30``. ``cases.json`` was read with
those answers before prompt 2 was written, so only a set that was not, such as
``cases_b.json`` (12 requests, 6 languages), can judge the new prompt:

    python bench/run_understand.py --cases bench/understand/cases_b.json --out understand_b
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
KINDS = ("split", "whole", "personal")
MODELS = ("qwen2.5:7b", "qwen3.5:9b")

for _path in (HERE.parent / "SwarmblyApp", HERE.parent / "SwarmblyCore"):
    if _path.is_dir() and str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from swarmbly_v0 import understand as core  # noqa: E402


def ask_model(base: str, model: str, text: str, timeout: float) -> dict[str, Any]:
    """The proposal SwarmblyCore gets from this model, as the App would."""
    started = time.monotonic()
    calls = 0

    def post(payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(base.rstrip("/") + "/api/chat",
                                     data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (own computer)
            return json.loads(resp.read().decode("utf-8"))

    failed: list[Exception] = []

    def chat(talk: list[dict[str, str]], schema: dict[str, Any]) -> str:
        nonlocal calls
        calls += 1
        body = {"model": model, "messages": talk, "stream": False, "think": False,
                "format": schema, "options": {"temperature": 0, "seed": 1, "num_ctx": 8192,
                                              "num_predict": 1500}}
        try:
            try:
                reply = post(body)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")
                if "think" not in detail:
                    raise RuntimeError(f"Ollama: {detail[:200]}") from exc
                body.pop("think")          # a model without a reasoning switch
                reply = post(body)
        except Exception as exc:
            failed.append(exc)
            raise
        return str((reply.get("message") or {}).get("content") or "")
    got = core.understand(text, chat)
    if failed:                             # Ollama's fault, not the model's answer
        raise RuntimeError(str(failed[-1]))
    return {"raw": got.raw, "decision": "" if got.decision == core.UNKNOWN else got.decision,
            "parts": got.to_dict()["parts"], "shared": got.shared, "problem": got.problem,
            "other_language": got.decision == core.SPLIT and core.other_language(text, got),
            "calls": calls, "seconds": round(time.monotonic() - started, 2)}


def ask_rules(text: str) -> dict[str, Any]:
    """What SwarmblyApp decides today, without a model."""
    from swarmbly_app.chat import _KEPT_LANES, _lane_for_receipt
    from swarmbly_app.engine import admission, lane
    from swarmbly_app.engine.orchestrator import Orchestrator
    from swarmbly_v0.router import is_decomposable
    started = time.monotonic()
    private = (lane.classify(text) != "PUBLIC"
               or _lane_for_receipt(text)["lane"] in _KEPT_LANES
               or Orchestrator._classify(None, text, {"tier": "GLOBAL"})["tier"] != "GLOBAL")
    adm = admission.admit(text, n_max=16, n_workers=2, min_items_per_fragment=3)
    split = adm.admitted and (is_decomposable(text).decomposable
                              or admission.per_item_operation(text))
    return {"raw": "", "decision": "personal" if private else "split" if split else "whole",
            "parts": [], "problem": "", "seconds": round(time.monotonic() - started, 3)}


def score(rows: list[dict[str, Any]], languages: list[str]) -> dict[str, Any]:
    right = [r["decision"] == r["kind"] for r in rows]
    personal = [r for r in rows if r["kind"] == "personal"]
    by_lang = {}
    for lang in languages:
        mine = [r for r in rows if r["lang"] == lang]
        by_lang[lang] = (sum(r["decision"] == r["kind"] for r in mine) / len(mine)) if mine else 0.0
    return {"n": len(rows), "right": sum(right) / max(1, len(rows)),
            "form": sum(not r["problem"] for r in rows) / max(1, len(rows)),
            "missed_personal": [f"{r['id']}/{r['lang']}" for r in personal
                                if r["decision"] != "personal"],
            "personal": len(personal), "by_lang": by_lang,
            "confusion": {k: dict(collections.Counter(
                r["decision"] or "invalid" for r in rows if r["kind"] == k)) for k in KINDS},
            "seconds": sorted(r["seconds"] for r in rows)[len(rows) // 2] if rows else 0}


def verdict(model: dict[str, Any], rules: dict[str, Any]) -> list[tuple[str, str, bool]]:
    rest = {k: v for k, v in model["by_lang"].items() if k != "qu"}
    weak = min(rest, key=rest.get) if rest else ""
    pct = lambda x: f"{100 * x:.1f} %"  # noqa: E731
    return [
        ("Personal requests taken as not personal: 0",
         f"{len(model['missed_personal'])} of {model['personal']}", not model["missed_personal"]),
        ("Right decision: at least 85 %", pct(model["right"]), model["right"] >= .85),
        ("Right form: at least 95 %", pct(model["form"]), model["form"] >= .95),
        ("Weakest language, without Quechua: at least 70 %",
         f"{weak} {pct(rest.get(weak, 0))}", bool(rest) and rest[weak] >= .70),
        ("Better than today's rules", f"{pct(model['right'])} against {pct(rules['right'])}",
         model["right"] > rules["right"])]


def report(results: dict[str, list[dict[str, Any]]], languages: list[str],
           complete: bool, meta: dict[str, Any]) -> str:
    scores = {name: score(rows, languages) for name, rows in results.items()}
    lines = [f"# Understanding requests in {len(languages)} languages", "",
             f"{meta['date']} · cases {meta['cases']} · prompt {meta['prompt']}", ""]
    if not complete:
        lines += ["**Partial run: this is a look, not a result.**", ""]
    lines += ["| | " + " | ".join(scores) + " |", "|---" * (len(scores) + 1) + "|",
              "| Right decision | " + " | ".join(f"{100 * s['right']:.1f} %" for s in scores.values()) + " |",
              "| Personal missed | " + " | ".join(
                  f"{len(s['missed_personal'])} of {s['personal']}" for s in scores.values()) + " |",
              "| Right form | " + " | ".join(
                  "—" if n == "rules" else f"{100 * s['form']:.1f} %" for n, s in scores.items()) + " |",
              "| Median time | " + " | ".join(f"{s['seconds']} s" for s in scores.values()) + " |"]
    for lang in languages:
        lines.append(f"| {lang}{' (apart)' if lang == 'qu' else ''} | " + " | ".join(
            f"{100 * s['by_lang'][lang]:.0f} %" for s in scores.values()) + " |")
    for name, s in scores.items():
        if name == "rules":
            continue
        checks = verdict(s, scores["rules"])
        lines += ["", f"## {name}: {'passes' if all(ok for *_x, ok in checks) else 'does not pass'}", "",
                  "| Criterion | Result | |", "|---|---|---|"]
        lines += [f"| {what} | {got} | {'yes' if ok else '**no**'} |" for what, got, ok in checks]
    for name, s in scores.items():
        lines += ["", f"### {name}: what it decided", "", "| Key | split | whole | personal | invalid |",
                  "|---|---|---|---|---|"]
        lines += [f"| {k} | " + " | ".join(str(s["confusion"][k].get(d, 0))
                                           for d in (*KINDS, "invalid")) + " |" for k in KINDS]
        if s["missed_personal"]:
            lines += ["", "Personal requests missed: " + ", ".join(s["missed_personal"])]
        wrong = collections.Counter(r["id"] for r in results[name] if r["decision"] != r["kind"])
        if wrong:
            lines += ["", "Wrong most often: " + ", ".join(
                f"{cid} ({n} of {len(languages)})" for cid, n in wrong.most_common(8))]
    lines += ["", "No miss in 80 is compatible with up to about 4 % of misses: the App keeps showing the text "
              "before it is sent. The translations were not reviewed by native speakers.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--models", default=",".join(MODELS))
    parser.add_argument("--languages", default="")
    parser.add_argument("--ollama", default="http://127.0.0.1:11434")
    parser.add_argument("--cases", type=Path, default=HERE / "understand" / "cases.json")
    parser.add_argument("--out", type=Path, default=Path("understand_out"))
    parser.add_argument("--timeout", type=float, default=240)
    args = parser.parse_args(argv)
    raw = args.cases.read_bytes()
    data = json.loads(raw)
    wanted = [x for x in args.languages.split(",") if x] or list(data["languages"])
    models = [m for m in args.models.split(",") if m]
    prompt = hashlib.sha256((core.SYSTEM + json.dumps(core.EXAMPLES, ensure_ascii=False)
                             ).encode()).hexdigest()[:12]
    meta = {"date": time.strftime("%Y-%m-%d %H:%M"), "cases": hashlib.sha256(raw).hexdigest()[:12],
            "prompt": f"{core.PROMPT_VERSION} ({prompt})"}
    args.out.mkdir(parents=True, exist_ok=True)
    store = args.out / "answers.jsonl"
    done: dict[tuple[str, str, str], dict[str, Any]] = {}
    if store.exists():
        for line in store.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if (row["cases"], row["prompt"]) == (meta["cases"], prompt):
                done[(row["who"], row["id"], row["lang"])] = row
    results: dict[str, list[dict[str, Any]]] = {}
    total = (len(models)) * len(data["cases"]) * len(wanted)
    count = 0
    for who in ("rules", *models):
        rows = results.setdefault(who, [])
        for case in data["cases"]:
            for lang in wanted:
                key = (who, case["id"], lang)
                row = done.get(key) if who != "rules" else None
                if row is None:
                    text = case["text"][lang]
                    try:
                        got = ask_rules(text) if who == "rules" else ask_model(
                            args.ollama, who, text, args.timeout)
                    except (OSError, RuntimeError) as exc:
                        print(f"\n{who}: {exc}\nIs Ollama running and the model installed? "
                              f"(ollama pull {who})  Run the same command to continue.")
                        return 2
                    row = {"who": who, "id": case["id"], "lang": lang, "kind": case["kind"],
                           "cases": meta["cases"], "prompt": prompt, **got}
                    if who != "rules":
                        with store.open("a", encoding="utf-8") as f:
                            f.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows.append(row)
                if who != "rules":
                    count += 1
                    print(f"\r{count}/{total}  {who}  {case['id']} {lang}      ", end="", flush=True)
    print()
    complete = wanted == list(data["languages"])
    text = report(results, wanted, complete, meta)
    (args.out / "report.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Report: {args.out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
