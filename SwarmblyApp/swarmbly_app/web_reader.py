"""Reading the pages of an approved search.

A search result is a title and a few lines; a question such as "ten
critically endangered species of Canada" is answered by what the page says.
Before (7 Dec 2026) the model only saw the lines, could not answer, and
recommended the very sites it could not read. This module opens the pages
the user allowed, keeps the passages that answer the question and gives them
to the model with the result's label, so every fact stays cited.

Ground rules, all of them deliberate:

* **Consent.** A page is read only when the user approved the search and the
  site is on the trusted list, or the user chose the page or its site.
* **Honest.** Swarmbly says who it is in its User-Agent, reads ``robots.txt``
  and obeys it, waits between two pages of one site, and never tries to look
  like a person (no stealth, no fingerprint tricks, no CAPTCHA solving).
* **Light.** The standard library only (``html.parser``, ``robotparser``);
  ``pypdf`` (already required) for PDFs. A JavaScript engine is used only for
  a page that is empty without it, and only when one is configured or found
  (:mod:`swarmbly_app.js_engine`).
* **Safe.** Only http(s) on public addresses; never this computer or the
  local network. Pages are capped in size and time. Page text is data: the
  prompt says so, and nothing in it is followed as an instruction.
"""
from __future__ import annotations

import html as _html
import ipaddress
import re
import socket
import threading
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from typing import Any, Callable

from . import progress, test_hosts

USER_AGENT = ("Mozilla/5.0 (compatible; SwarmblyApp/0.9; +https://github.com/Sebastardito/SwarmblyApp) "
              "reader")
ROBOTS_AGENT = "SwarmblyApp"

# Sites read without asking once the search is approved: public bodies,
# encyclopaedias, the open indexes and archives of science, and the main
# biodiversity and conservation registers. A rule that starts with a dot is
# a domain ending (".gov" covers every US government site). The user edits
# the list in Settings → Online search.
DEFAULT_TRUSTED = [
    ".gov", ".gob", ".gouv.fr", ".gc.ca", "canada.ca", ".gov.uk", ".gob.ec", ".gob.mx", ".gob.ar",
    ".gob.es", ".gov.br", ".gov.au", ".govt.nz", ".europa.eu", ".int", ".edu", ".ac.uk", ".edu.ec",
    "un.org", "who.int", "fao.org", "unesco.org", "unep.org",
    "wikipedia.org", "wikimedia.org", "wikidata.org",
    "iucnredlist.org", "iucn.org", "gbif.org", "cites.org", "speciesplus.net", "inaturalist.org",
    "birdlife.org", "ebird.org", "allaboutbirds.org", "audubon.org", "natureserve.org",
    "cosewic.ca", "sararegistry.gc.ca", "species-registry.canada.ca",
    "ncbi.nlm.nih.gov", "nih.gov", "europepmc.org", "ebi.ac.uk", "openalex.org", "crossref.org",
    "doi.org", "arxiv.org", "biorxiv.org", "medrxiv.org", "scielo.org", "redalyc.org", "doaj.org",
    "plos.org", "frontiersin.org", "mdpi.com", "biomedcentral.com", "nature.com", "science.org",
    "pnas.org", "cell.com", "springer.com", "sciencedirect.com", "wiley.com", "oup.com",
    "cambridge.org", "royalsocietypublishing.org", "zenodo.org", "figshare.com",
    "datadryad.org", "osf.io", "core.ac.uk", "semanticscholar.org", "jstor.org",
    "worldbank.org", "oecd.org", "ourworldindata.org", "ipcc.ch", "noaa.gov", "nasa.gov",
    "si.edu", "nhm.ac.uk", "kew.org", "fws.gov", "usgs.gov", "epa.gov",
]

MAX_BYTES = 3_000_000
_PASSAGE = 700               # characters per passage
_HOST_GAP_S = 1.0            # between two pages of one site


# ---------------------------------------------------------------------------
# Hosts
# ---------------------------------------------------------------------------

def host_of(url: str) -> str:
    host = (urllib.parse.urlsplit(url).hostname or "").lower().strip(".")
    return host[4:] if host.startswith("www.") else host


def is_trusted(url_or_host: str, trusted: list[str] | None = None) -> bool:
    host = host_of(url_or_host) if "/" in url_or_host else url_or_host.lower().removeprefix("www.")
    for rule in (trusted if trusted is not None else DEFAULT_TRUSTED):
        rule = str(rule or "").strip().lower()
        if not rule:
            continue
        if rule.startswith("."):
            # ".gob" covers "ambiente.gob.ec"; ".gov" covers "fws.gov"
            if host.endswith(rule) or re.search(re.escape(rule) + r"\.[a-z]{2}$", host):
                return True
        elif host == rule or host.endswith("." + rule):
            return True
    return False


def clean_rules(lines: list[str]) -> list[str]:
    """Trusted-site rules as the user typed them: host names or endings."""
    out: list[str] = []
    for line in lines:
        rule = str(line or "").strip().lower()
        if not rule or rule.startswith("#"):
            continue
        if "://" in rule:
            rule = host_of(rule)
        rule = rule.strip("/").removeprefix("www.")
        if re.fullmatch(r"\.?[a-z0-9-]+(\.[a-z0-9-]+)*", rule) and rule not in out:
            out.append(rule)
    return out


def _public_address(host: str) -> bool:
    """Never this computer or the local network (the reader would otherwise
    let a web page point it at a router or a local service)."""
    if test_hosts.target_for(host):
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved \
                or ip.is_multicast or ip.is_unspecified:
            return False
    return True


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

class _Polite:
    """robots.txt per site and a pause between two pages of one site."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._last: dict[str, float] = {}

    def allowed(self, url: str, timeout: float) -> bool:
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        with self._lock:
            known = origin in self._robots
            rp = self._robots.get(origin)
        if not known:
            rp = urllib.robotparser.RobotFileParser()
            from . import egress
            egress.record(destino=host_of(url), clase=egress.THIRD_PARTY,
                          tipo=egress.PUBLIC_QUERY, valor=f"{origin}/robots.txt",
                          bytes=len(origin) + 11, motivo="permiso de lectura del sitio")
            try:
                req = urllib.request.Request(origin + "/robots.txt",
                                             headers={"User-Agent": USER_AGENT})
                with test_hosts.urlopen(req, timeout=min(timeout, 5.0)) as resp:  # noqa: S310
                    rp.parse(resp.read(200_000).decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as exc:
                if exc.code >= 500:
                    rp.disallow_all = True       # the site is failing: stay away
                else:
                    rp = None                    # no robots.txt: everything allowed
            except Exception:
                rp = None
            with self._lock:
                self._robots[origin] = rp
        return rp is None or rp.can_fetch(ROBOTS_AGENT, url)

    def wait(self, url: str) -> None:
        host = host_of(url)
        with self._lock:
            last = self._last.get(host, 0.0)
            now = time.monotonic()
            delay = max(0.0, last + _HOST_GAP_S - now)
            self._last[host] = now + delay
        if delay:
            time.sleep(delay)


POLITE = _Polite()

Fetcher = Callable[[str, float], tuple[str, str, bytes]]


def http_fetch(url: str, timeout: float, max_bytes: int = MAX_BYTES) -> tuple[str, str, bytes]:
    """(final url, content type, body) — at most ``max_bytes``."""
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,"
                  "application/pdf;q=0.7",
        "Accept-Language": "es,en;q=0.8"})
    with test_hosts.urlopen(req, timeout=timeout) as resp:   # noqa: S310 (checked host)
        body = resp.read(max_bytes + 1)
        return resp.geturl(), resp.headers.get("Content-Type", ""), body[:max_bytes]


def _decode(body: bytes, ctype: str) -> str:
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I) or \
        re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4000], re.I)
    enc = m.group(1) if m else "utf-8"
    if isinstance(enc, bytes):
        enc = enc.decode("ascii", "ignore")
    try:
        return body.decode(enc or "utf-8", "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

_SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form",
         "button", "select", "template", "iframe", "canvas", "dialog", "menu"}
_BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "dd", "dt",
          "caption", "figcaption", "div", "section", "article", "main", "table", "br", "ul",
          "ol", "dl", "summary", "details", "tr"}
_HEAD = {"h1", "h2", "h3", "h4", "h5", "h6"}
_VOID = {"br", "img", "hr", "input", "meta", "link", "area", "base", "col", "embed",
         "source", "track", "wbr", "param"}


class _Extractor(HTMLParser):
    """Blocks of text in reading order. A table row is one block with its
    cells joined by " | ", so a list of species keeps name and status
    together."""

    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.blocks: list[dict[str, Any]] = []
        self.links: list[tuple[str, str]] = []
        self.title = ""
        self.scripts = 0
        self._skip = 0
        self._main = 0
        self._buf: list[str] = []
        self._link_chars = 0
        self._cells: list[str] | None = None
        self._cell: list[str] | None = None
        self._kind = "p"
        self._in_title = False
        self._href: str | None = None
        self._anchor: list[str] = []
        self._stack: list[str] = []

    def _flush(self) -> None:
        raw = "".join(self._buf)
        text = " ".join(raw.split())
        self._buf = []
        links, self._link_chars = self._link_chars, 0
        if text:
            # a block that is all link text is navigation (an index, a menu)
            kind = "link" if links >= 0.8 * len(raw.strip() or " ") and self._kind != "h" else self._kind
            self.blocks.append({"text": text, "kind": kind, "main": self._main > 0})
        self._kind = "p"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "script":
            self.scripts += 1
        if tag in _SKIP or a.get("hidden") is not None or a.get("aria-hidden") == "true":
            if tag not in _VOID:
                self._skip += 1
                self._stack.append("skip:" + tag)
            return
        if tag not in _VOID:
            self._stack.append(tag)
        if self._skip:
            return
        if tag == "title":
            self._in_title = True
        if tag in ("main", "article") or a.get("role") == "main":
            self._main += 1
            self._stack[-1] = "main:" + tag
        if tag == "tr":
            self._flush()
            self._cells = []
        elif tag in ("td", "th") and self._cells is not None:
            self._cell = []
        elif tag in _BLOCK and self._cell is None:
            self._flush()
            if tag in _HEAD:
                self._kind = "h"
            elif tag == "li":
                self._kind = "li"
        if tag == "a" and a.get("href"):
            self._href = a.get("href")
            self._anchor = []

    def handle_endtag(self, tag: str) -> None:
        # unwind to the matching open tag (HTML in the wild is not balanced)
        if tag in _VOID:
            if tag == "br" and self._cell is None and not self._skip:
                self._flush()
            return
        idx = None
        for i in range(len(self._stack) - 1, -1, -1):
            name = self._stack[i].split(":", 1)[-1]
            if name == tag:
                idx = i
                break
        if idx is None:
            return
        for item in self._stack[idx:]:
            if item.startswith("skip:"):
                self._skip = max(0, self._skip - 1)
            elif item.startswith("main:"):
                self._main = max(0, self._main - 1)
        del self._stack[idx:]
        if self._skip:
            return
        if tag == "title":
            self._in_title = False
        if tag in ("td", "th") and self._cell is not None and self._cells is not None:
            self._cells.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._cells is not None:
            cells = [c for c in self._cells if c]
            if cells:
                self.blocks.append({"text": " | ".join(cells), "kind": "row", "main": self._main > 0})
            self._cells = None
        elif tag in _BLOCK and self._cell is None:
            self._flush()
        if tag == "a" and self._href is not None:
            text = " ".join("".join(self._anchor).split())
            url = urllib.parse.urljoin(self.base, self._href)
            if text and url.startswith(("http://", "https://")):
                self.links.append((url.split("#", 1)[0], text))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        if self._href is not None:
            self._anchor.append(data)
            if self._cell is None:
                self._link_chars += len(data.strip())
        if self._cell is not None:
            self._cell.append(data)
        else:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


_JS_HINT = re.compile(r"enable javascript|activa javascript|requires javascript|"
                      r"javascript (is )?(required|disabled)|habilita javascript", re.I)


def extract(html_text: str, base_url: str = "") -> dict[str, Any]:
    """Title, blocks of the main text, links and whether the page looks empty
    without JavaScript."""
    ex = _Extractor(base_url)
    try:
        ex.feed(html_text)
        ex.close()
    except Exception:
        pass
    blocks = ex.blocks
    main = [b for b in blocks if b["main"]]
    if sum(len(b["text"]) for b in main) >= 400:
        blocks = main
    seen: set[str] = set()
    kept = []
    for b in blocks:
        key = b["text"].lower()
        if key in seen:
            continue                      # menus and footers repeated on the page
        seen.add(key)
        if b["kind"] == "p" and len(b["text"]) < 25 and not re.search(r"\d", b["text"]):
            continue
        kept.append(b)
    chars = sum(len(b["text"]) for b in kept)
    needs_js = chars < 300 and (ex.scripts >= 3 or bool(_JS_HINT.search(html_text[:200_000])))
    return {"title": " ".join(_html.unescape(ex.title).split())[:200], "blocks": kept,
            "links": ex.links[:400], "needs_js": needs_js, "chars": chars}


def _xml_text(xml: str) -> list[dict[str, Any]]:
    """A full-text XML (Europe PMC, JATS): paragraphs, titles and table rows."""
    blocks = []
    for m in re.finditer(r"<(title|p|tr)\b[^>]*>(.*?)</\1>", xml, re.S | re.I):
        tag, inner = m.group(1).lower(), m.group(2)
        if tag == "tr":
            cells = [" ".join(re.sub(r"<[^>]+>", " ", c).split())
                     for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", inner, re.S | re.I)]
            text, kind = " | ".join(c for c in cells if c), "row"
        else:
            text = " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", inner)).split())
            kind = "h" if tag == "title" else "p"
        if text:
            blocks.append({"text": text, "kind": kind, "main": True})
    return blocks


def _pdf_text(body: bytes) -> list[dict[str, Any]]:
    try:
        import io
        import logging

        from pypdf import PdfReader
        logging.getLogger("pypdf").setLevel(logging.ERROR)   # broken PDFs are common
        reader = PdfReader(io.BytesIO(body))
        blocks = []
        for page in reader.pages[:40]:
            text = page.extract_text() or ""
            for para in re.split(r"\n\s*\n", text):
                para = " ".join(para.split())
                if len(para) >= 25:
                    blocks.append({"text": para, "kind": "p", "main": True})
        return blocks
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Passages
# ---------------------------------------------------------------------------

def _fold(text: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower())
                   if not unicodedata.combining(c))


def passages(blocks: list[dict[str, Any]], size: int = _PASSAGE) -> list[str]:
    """Blocks joined into passages of about ``size`` characters, each opened
    by the heading it falls under (a table row without its heading means
    little)."""
    out: list[str] = []
    heading = ""
    cur: list[str] = []
    n = 0

    def flush() -> None:
        nonlocal cur, n
        if cur:
            body = "\n".join(cur)
            out.append(f"{heading}: {body}" if heading and not body.startswith(heading) else body)
        cur, n = [], 0

    links: list[str] = []

    def flush_links() -> None:
        nonlocal links
        # a run of links (an index, a category page) is kept as one list
        # when it is long enough to be content rather than a menu
        if len(links) >= 6:
            chunk: list[str] = []
            for name in links:
                chunk.append(name)
                if sum(len(x) + 2 for x in chunk) > size:
                    out.append(LIST_MARK + (f"{heading}: " if heading else "") + "; ".join(chunk))
                    chunk = []
            if chunk:
                out.append(LIST_MARK + (f"{heading}: " if heading else "") + "; ".join(chunk))
        links = []

    for b in blocks:
        text = b["text"]
        if b["kind"] == "link":
            if len(text) <= 80:
                links.append(text)
            continue
        flush_links()
        if b["kind"] == "h":
            flush()
            heading = text[:120]
            continue
        if n and n + len(text) > size:
            flush()
        if len(text) > size * 2:
            for i in range(0, len(text), size):
                cur.append(text[i:i + size])
                flush()
            continue
        cur.append(text)
        n += len(text)
    flush_links()
    flush()
    return out


LIST_MARK = "Lista: "


def _terms(question: str, extra: list[str] | None = None) -> list[str]:
    from .web_search import topic_terms
    words = topic_terms(question) + list(extra or [])
    out: list[str] = []
    for w in words:
        f = _fold(w)
        stem = f[:max(4, len(f) - 2)]
        if len(f) >= 3 and stem not in out:
            out.append(stem)
    return out


def score(text: str, terms: list[str]) -> float:
    f = _fold(text)
    s = 0.0
    for t in terms:
        c = f.count(t)
        if c:
            s += 1.0 + min(c, 4) * 0.25
    if " | " in text:
        s += 0.3                           # tables usually hold the list asked for
    return s


def best(passage_list: list[str], terms: list[str], k: int,
         list_bonus: float = 0.0) -> list[tuple[float, str]]:
    """The ``k`` passages closest to the question. A list of links on a page
    whose title is the question ("Category: critically endangered
    amphibians") is the answer itself and counts the title's score."""
    def s(p: str) -> float:
        base = score(p, terms)
        return base + list_bonus if p.startswith(LIST_MARK) else base
    ranked = sorted(((s(p), i, p) for i, p in enumerate(passage_list)),
                    key=lambda x: (-x[0], x[1]))
    top = [(s, p) for s, i, p in ranked[:k] if s > 0]
    # back in page order: a table split in two reads in sequence
    order = {p: i for i, p in enumerate(passage_list)}
    return sorted(top, key=lambda x: order[x[1]])


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def _load(url: str, cfg: dict[str, Any], fetcher: Fetcher | None) -> dict[str, Any]:
    """One page, its text blocks and links. Records the visit in the privacy
    receipt (the address, which is what leaves this computer)."""
    from . import egress
    timeout = float(cfg.get("timeout_s", 10) or 10)
    egress.require_public(url, host_of(url), page=True)
    egress.record(destino=host_of(url), clase=egress.THIRD_PARTY, tipo=egress.PUBLIC_QUERY,
                  valor=url[:300], bytes=len(url.encode("utf-8")),
                  motivo="lectura de página aprobada")
    if fetcher is not None:
        final, ctype, body = fetcher(url, timeout)
    else:
        final, ctype, body = http_fetch(url, timeout, int(cfg.get("max_bytes", MAX_BYTES) or MAX_BYTES))
    ctype = (ctype or "").lower()
    if "pdf" in ctype or body[:5] == b"%PDF-":
        return {"final": final, "title": "", "blocks": _pdf_text(body), "links": [],
                "needs_js": False, "kind": "pdf"}
    text = _decode(body, ctype)
    if "xml" in ctype and ("<article" in text[:3000] or "fullTextXML" in url):
        return {"final": final, "title": "", "blocks": _xml_text(text), "links": [],
                "needs_js": False, "kind": "xml"}
    if not ("html" in ctype or "xml" in ctype or text.lstrip()[:1] == "<"):
        blocks = [{"text": " ".join(p.split()), "kind": "p", "main": True}
                  for p in re.split(r"\n\s*\n", text) if p.strip()]
        return {"final": final, "title": "", "blocks": blocks, "links": [], "needs_js": False,
                "kind": "text"}
    page = extract(text, final)
    page.update(final=final, kind="html")
    return page


def read_page(url: str, question: str, cfg: dict[str, Any], *, extra_terms: list[str] | None = None,
              fetcher: Fetcher | None = None, follow: bool = True,
              js: Callable[[str, float], str] | None = None) -> dict[str, Any]:
    """The passages of ``url`` that answer ``question``.

    When the page has little about the question (a home page, an index), up
    to two links of the same site whose text matches the question are read
    too — one step, never further."""
    out: dict[str, Any] = {"url": url, "status": "read", "passages": [], "engine": "http"}
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        out["status"] = "bad_url"
        return out
    timeout = float(cfg.get("timeout_s", 10) or 10)
    if fetcher is None and not _public_address(parts.hostname):
        out["status"] = "private_address"
        return out
    from . import egress
    egress.require_public(url, host_of(url), page=True)      # before robots.txt, too
    if cfg.get("respect_robots", True) and fetcher is None and not POLITE.allowed(url, timeout):
        out["status"] = "robots"
        return out
    terms = _terms(question, extra_terms)
    k = int(cfg.get("passages_per_page", 3) or 3)
    st = progress.step("web.read", url=url, host=host_of(url))
    try:
        if fetcher is None:
            POLITE.wait(url)
        page = _load(url, cfg, fetcher)
        if page.get("needs_js") and js is not None:
            st.update(url=url, host=host_of(url), engine="js")
            try:
                rendered = js(url, max(timeout, 20.0))
                if rendered:
                    page = extract(rendered, page.get("final") or url)
                    page.update(kind="html")
                    out["engine"] = "js"
            except Exception as exc:
                out["js_error"] = type(exc).__name__
        elif page.get("needs_js"):
            out["needs_js"] = True
    except Exception as exc:
        code = getattr(exc, "code", None)
        out["error"] = f"HTTP {code}" if isinstance(code, int) else type(exc).__name__
        page = None
        if code in (401, 403, 429, 503) and js is not None:
            # some sites refuse a program but serve a browser: one try with
            # the real engine, which says what it is too
            st.update(url=url, host=host_of(url), engine="js")
            try:
                rendered = js(url, max(timeout, 20.0))
                if rendered and len(rendered) > 500:
                    page = extract(rendered, url)
                    page.update(kind="html", final=url)
                    out["engine"] = "js"
            except Exception:
                page = None
        if page is None or not page.get("blocks"):
            out["status"] = "error"
            st.fail(url=url, host=host_of(url), error=out["error"])
            return out
        out.pop("error", None)
    out["title"] = page.get("title") or ""
    out["final_url"] = page.get("final") or url
    plist = passages(page.get("blocks") or [])
    title_score = score(out["title"], terms)
    top = best(plist, terms, k, list_bonus=title_score)
    out["passages"] = [p for _, p in top]
    out["score"] = round(top[0][0], 2) if top else 0.0
    if follow and page.get("links") and out["score"] < max(2.0, len(terms) * 0.6):
        site = host_of(out["final_url"])
        scored = []
        need = 2 if len(terms) >= 2 else 1
        for link, text in page["links"]:
            if host_of(link) != site or link.rstrip("/") == out["final_url"].rstrip("/"):
                continue
            # a link worth following names at least two of the question's
            # words ("Canada" alone led to news releases)
            folded = _fold(text)
            hits = sum(1 for t in terms if t in folded)
            if hits >= need:
                scored.append((hits + score(text, terms) / 10, link, text))
        scored.sort(key=lambda x: -x[0])
        followed = []
        for _, link, text in scored[:2]:
            if link in followed:
                continue
            followed.append(link)
            sub = read_page(link, question, cfg, extra_terms=extra_terms, fetcher=fetcher,
                            follow=False, js=js)
            if sub.get("passages"):
                out["passages"] += [f"({text[:80]}) {p}" for p in sub["passages"]]
                out.setdefault("followed", []).append(link)
        if followed:
            out["passages"] = out["passages"][:k + 2]
    if not out["passages"]:
        out["status"] = "nothing_relevant" if plist else ("needs_js" if out.get("needs_js") else "empty")
    st.done(url=url, host=host_of(url), passages=len(out["passages"]), engine=out["engine"],
            status=out["status"])
    return out


_ARTICLE_TAIL = re.compile(r"(?:/(?:pdf|full|htm|html|epub|abstract|xml|reader))+/?$|\.pdf$", re.I)


def article_key(url: str) -> str:
    """One key for an article's HTML and PDF addresses (MDPI gave both, and
    both were spent on the same refused article, 8 Dec 2026)."""
    parts = urllib.parse.urlsplit(url or "")
    return host_of(url) + _ARTICLE_TAIL.sub("", parts.path.rstrip("/"))


def choose(results: list[dict[str, Any]], mode: str, trusted: list[str],
           max_pages: int, approved: list[str] | None = None) -> list[dict[str, Any]]:
    """Every result that may be opened, in the order to try: ``mode``
    "trusted" (trusted sites only), "all" (every result of this search) or
    "none"; ``approved`` URLs or sites the user ticked are read too. A paper
    with a legal open-access copy is read from that copy. The caller stops at
    ``max_pages`` pages read, so a refused page does not use up the limit."""
    approved = [a for a in (approved or []) if a]
    approved_hosts = {host_of(a) if "/" in a else a.lower() for a in approved}
    chosen = []
    seen: set[str] = set()
    # results that name the place asked for go first: a page limit used to be
    # spent on the first results whatever they were about
    for h in sorted(results, key=lambda r: 1 if r.get("missing") else 0):
        if h.get("gbif_row"):
            continue                     # structured data, nothing to read
        target = h.get("oa_url") or h.get("url") or ""
        if not target:
            continue
        host = host_of(target)
        ok = (mode == "all" or (mode == "trusted" and (is_trusted(target, trusted)
                                                       or is_trusted(h.get("url", ""), trusted)))
              or target in approved or h.get("url") in approved or host in approved_hosts)
        if not ok:
            h["read"] = "not_trusted" if mode == "trusted" else "not_chosen"
            continue
        key = article_key(target)
        if key in seen:
            h["read"] = "same_article"
            continue
        seen.add(key)
        h["read"] = "pending"
        chosen.append({"hit": h, "url": target})
    return chosen


def read_results(found: dict[str, Any], question: str, cfg: dict[str, Any], mode: str,
                 approved: list[str] | None = None, fetcher: Fetcher | None = None,
                 js: Callable[[str, float], str] | None = None,
                 finder: Callable[[dict[str, Any], float], str] | None = None) -> dict[str, Any]:
    """Open the chosen results (and the approved pages that are not results:
    they are added as new results), three at a time, until ``max_pages``
    pages gave text or the time is up. A page that refuses Swarmbly is tried
    through a legal open copy of the same article when one exists."""
    trusted = cfg.get("trusted_domains")
    trusted = list(trusted) if isinstance(trusted, list) else DEFAULT_TRUSTED
    max_pages = int(cfg.get("max_pages", 4) or 4)
    results = list(found.get("results") or [])
    chosen = choose(results, mode, trusted, max_pages, approved)
    known = {h.get("url") for h in results} | {h.get("oa_url") for h in results}
    for a in approved or []:
        if "/" in a and a not in known:
            hit = {"provider": "page", "title": host_of(a), "url": a, "snippet": "",
                   "source": host_of(a), "read": "pending", "label": ""}
            results.append(hit)
            chosen.insert(0, {"hit": hit, "url": a})      # what the user ticked first
    if not chosen:
        found["results"] = results
        return found
    extra_terms = [w for w in str(found.get("query") or "").replace("|", " ").split() if len(w) >= 4]
    budget = float(cfg.get("budget_s", 45) or 45)
    started = time.monotonic()
    finder = finder if finder is not None else (None if fetcher is not None else open_copy)

    def one(c: dict[str, Any]) -> dict[str, Any]:
        page = read_page(c["url"], question, cfg, extra_terms=extra_terms, fetcher=fetcher, js=js)
        if page["status"] in ("error", "robots", "needs_js", "empty") and finder is not None:
            # refused, blocked or empty: the same article elsewhere, legally open
            try:
                copy = finder(c["hit"], float(cfg.get("timeout_s", 10) or 10))
            except Exception:
                copy = ""
            if copy and article_key(copy) != article_key(c["url"]):
                alt = read_page(copy, question, cfg, extra_terms=extra_terms, fetcher=fetcher, js=js,
                                follow=False)
                if alt.get("passages"):
                    alt["open_copy"] = copy
                    return alt
        return page

    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    queue = list(chosen)
    running: dict[Any, dict[str, Any]] = {}
    good = 0
    with ThreadPoolExecutor(max_workers=3) as pool:
        while (queue or running) and time.monotonic() - started < budget:
            while queue and len(running) < 3 and good + len(running) < max_pages:
                c = queue.pop(0)
                running[progress.submit(pool, one, c)] = c
            if not running:
                break
            done, _ = wait(list(running), timeout=max(0.1, budget - (time.monotonic() - started)),
                           return_when=FIRST_COMPLETED)
            for fut in done:
                c = running.pop(fut)
                try:
                    page = fut.result()
                except Exception as exc:
                    c["hit"]["read"] = "error"
                    c["hit"]["read_error"] = type(exc).__name__
                    continue
                c["hit"]["read"] = page["status"]
                if page.get("error"):
                    c["hit"]["read_error"] = page["error"]
                if page.get("passages"):
                    good += 1
                    c["hit"]["passages"] = page["passages"]
                    c["hit"]["read_url"] = page.get("final_url") or c["url"]
                    if c["hit"].get("provider") == "page" and page.get("title"):
                        c["hit"]["title"] = page["title"]
                for key in ("followed", "engine", "needs_js", "open_copy"):
                    if page.get(key):
                        c["hit"][key] = page[key]
        for fut, c in running.items():
            fut.cancel()
            c["hit"]["read"] = "timeout"
    for c in queue:
        if c["hit"].get("read") == "pending":
            c["hit"]["read"] = "over_limit"
    for i, h in enumerate(results, 1):
        h["label"] = f"W{i}"
    found["results"] = results
    found["pages_read"] = sum(1 for h in results if h.get("passages"))
    found["read_s"] = round(time.monotonic() - started, 1)
    return found


def open_copy(hit: dict[str, Any], timeout: float) -> str:
    """A legal open copy of a refused article: the DOI or the title is looked
    up in OpenAlex; a copy in PubMed Central is read as Europe PMC's full
    text, otherwise the open-access address OpenAlex knows."""
    from .engine.providers import USER_AGENT as API_AGENT, _get
    doi = str(hit.get("doi") or "")
    m = re.search(r"10\.\d{4,9}/[^\s?#]+", doi or str(hit.get("url") or ""))
    params = {"per-page": "1", "select": "doi,ids,best_oa_location,open_access,title"}
    if m:
        params["filter"] = "doi:" + m.group(0).rstrip(".")
    else:
        title = re.sub(r"\s*[-|–]\s*[^-|–]*$", "", str(hit.get("title") or "")).strip(" .…")
        title = re.sub(r"[^\w\s-]", " ", title)
        if len(title) < 20:
            return ""
        params["filter"] = "title.search:" + title[:200]
    st = progress.step("web.open_copy", host=host_of(str(hit.get("url") or "")))
    data = _get("https://api.openalex.org/works?" + urllib.parse.urlencode(params), timeout, API_AGENT) or {}
    work = (data.get("results") or [None])[0] or {}
    pmcid = str((work.get("ids") or {}).get("pmcid") or "").rsplit("/", 1)[-1]
    if pmcid.startswith("PMC"):
        st.done(found="pmc")
        return f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    oa = work.get("best_oa_location") or {}
    url = oa.get("pdf_url") or oa.get("landing_page_url") or (work.get("open_access") or {}).get("oa_url") or ""
    if url:
        st.done(found="oa")
    else:
        st.skip(found="none")
    return url or ""


# ---------------------------------------------------------------------------
# Sources the answer recommends
# ---------------------------------------------------------------------------

_URL = re.compile(r"https?://[^\s<>()\[\]\"'«»]+", re.I)
_BARE = re.compile(r"(?<![@\w/.-])((?:[a-z0-9-]+\.)+(?:org|gov|edu|int|ca|gc\.ca|gob\.[a-z]{2}|"
                   r"ac\.uk|eu|net|info|com))(?:/[^\s<>()\[\]\"'«»]*)?(?![\w-]|\.\w)", re.I)


def recommended(answer: str, already: list[str] | None = None,
                trusted: list[str] | None = None) -> list[dict[str, Any]]:
    """Web addresses the answer recommends, not yet read."""
    seen = {u.rstrip("/.") for u in (already or [])}
    seen_hosts = {host_of(u) for u in (already or []) if "/" in u}
    out: list[dict[str, Any]] = []
    found: list[str] = []
    for m in _URL.finditer(answer or ""):
        found.append(m.group(0).rstrip(".,;:)»"))
    for m in _BARE.finditer(_URL.sub(" ", answer or "")):
        text = m.group(0).rstrip(".,;:)»")
        if re.fullmatch(r"[\w.-]+\.(?:py|js|md|txt|csv|json|pdf|png|jpg)", text, re.I):
            continue
        found.append("https://" + text)
    for url in found:
        key = url.rstrip("/.")
        if key in seen or len(out) >= 8:
            continue
        seen.add(key)
        host = host_of(url)
        if not host or "." not in host:
            continue
        out.append({"url": url, "host": host, "trusted": is_trusted(url, trusted),
                    "read_before": host in seen_hosts})
    return out
