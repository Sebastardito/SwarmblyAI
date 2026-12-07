"""Each web module (``const X = (() => { … return { a, b }; })();``) must only
export names it declares itself.

A name returned by the wrong module is a ReferenceError when the script loads,
which stops the rest of the file: in 0.8.x the chat module's ``useTeam`` and
``refreshTeams`` were returned by the Explore module, so ``App.register("chat")``
never ran and the chat view did not appear.  The check is static and follows
the project's layout: module bodies are indented two spaces.
"""
from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "swarmbly_app" / "web" / "js"
START = re.compile(r"^(?:const|let|var) (\w+) = \(\(\) => \{\s*$")
END = re.compile(r"^\}\)\(\);\s*$")
RETURN = re.compile(r"^  return \{([^}]*)\};\s*$")


def modules(text: str):
    lines = text.splitlines()
    name, body = None, []
    for line in lines:
        if name is None:
            m = START.match(line)
            if m:
                name, body = m.group(1), []
            continue
        if END.match(line):
            yield name, body
            name = None
            continue
        body.append(line)


def declared(body: list[str], ident: str) -> bool:
    pattern = re.compile(
        rf"^  (?:async )?function\*? {re.escape(ident)}\s*\(|^  (?:const|let|var) {re.escape(ident)}\b")
    return any(pattern.match(line) for line in body)


def exports(body: list[str]) -> list[str]:
    for line in reversed(body):
        m = RETURN.match(line)
        if m:
            names = []
            for part in m.group(1).split(","):
                part = part.strip()
                if part and ":" not in part:
                    names.append(part)
            return names
    return []


def test_every_web_module_exports_only_its_own_names():
    problems = []
    checked = 0
    for path in sorted(JS.glob("*.js")):
        for name, body in modules(path.read_text(encoding="utf-8")):
            for ident in exports(body):
                checked += 1
                if not declared(body, ident):
                    problems.append(f"{path.name}: {name} returns {ident!r} but does not declare it")
    assert checked > 10
    assert not problems, "\n".join(problems)


def test_the_chat_module_exports_what_the_teams_view_calls():
    text = (JS / "chat.js").read_text(encoding="utf-8")
    mods = dict(modules(text))
    assert {"init", "show", "relabel", "useTeam", "refreshTeams"} <= set(exports(mods["Chat"]))
    assert exports(mods["Explore"]) == ["open"]


def test_stylesheet_images_load():
    """A data URI with a raw "#" (a colour) is cut at it and draws nothing: the
    background pattern of 7 Dec 2026 never showed. Images the stylesheet names
    exist."""
    import re
    from pathlib import Path
    web = Path(__file__).resolve().parents[1] / "swarmbly_app" / "web"
    css = (web / "css" / "style.css").read_text(encoding="utf-8")
    for uri in re.findall(r'url\("(data:image/svg\+xml,[^"]*)"\)', css):
        assert "#" not in uri
    for path in re.findall(r'url\("(/img/[^"]+)"\)', css):
        assert (web / path.lstrip("/")).is_file(), path
    assert 'url("/img/lattice.svg")' in css and 'url("/img/lattice-light.svg")' in css
