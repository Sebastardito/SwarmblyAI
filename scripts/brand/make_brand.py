#!/usr/bin/env python3
"""Build Swarmbly's wordmarks and lockups as plain SVG (no fonts, no scripts).

The style follows the project art (December 2026): the S traced from the art
(trace_s.py), slanted, made of bars that run cyan → green → blue, with motion
dashes; the network around it is violet and orange, which the name suffixes
(AI, App, LCE, Core) take.  Letters come from Montserrat ExtraBold (SIL Open
Font License), slanted like the S and filled with the same bars:

    python scripts/brand/make_brand.py --font Montserrat[wght].ttf --mark mark.svg --out docs/brand

Writes wordmark-<name>.svg and lockup-<name>.svg (the traced S and the name)
for SwarmblyAI, SwarmblyApp, SwarmblyLCE and SwarmblyCore, for a dark ground
and (``-light``) a light one.  The output is deterministic.
"""
from __future__ import annotations

import argparse
import math
import random
import re
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

PALETTES = {
    "dark": {
        "main": [(0.00, "#22d3f2"), (0.40, "#2fe39a"), (0.62, "#35e08a"), (0.84, "#22c8d8"), (1.00, "#2b8ef5")],
        "suffix": [(0.00, "#8b5cf6"), (0.55, "#c26cf0"), (1.00, "#ff9a3c")],
        "trail_main": "#22d3f2", "trail_low": "#2b8ef5", "trail_suffix": "#ff9a3c",
    },
    "light": {
        "main": [(0.00, "#0a95b8"), (0.40, "#0f9e5e"), (0.62, "#0e9655"), (0.84, "#0b8a9c"), (1.00, "#1764c8")],
        "suffix": [(0.00, "#6d3ee0"), (0.55, "#9b3fd0"), (1.00, "#d96a0b")],
        "trail_main": "#0a95b8", "trail_low": "#1764c8", "trail_suffix": "#d96a0b",
    },
}
SLANT = -11          # degrees, as the bars of the S lean
NAMES = {"swarmblyai": ("Swarmbly", "AI"), "swarmblyapp": ("Swarmbly", "App"),
         "swarmblylce": ("Swarmbly", "LCE"), "swarmblycore": ("Swarmbly", "Core")}


def load_font(path: str) -> TTFont:
    font = TTFont(path)
    if "fvar" in font:
        font = instancer.instantiateVariableFont(font, {"wght": 800})
    return font


def outline(font: TTFont, text: str, x0: float, baseline: float, size: float,
            tracking: float = 0.0) -> tuple[str, float, tuple[float, float, float, float]]:
    """SVG path data for ``text`` at ``size`` px, its advance and its bounds."""
    cmap = font.getBestCmap()
    glyphs = font.getGlyphSet()
    scale = size / font["head"].unitsPerEm
    pen = SVGPathPen(glyphs)
    bounds = BoundsPen(glyphs)
    x = x0
    for ch in text:
        name = cmap[ord(ch)]
        t = (scale, 0, 0, -scale, x, baseline)
        glyphs[name].draw(TransformPen(pen, t))
        glyphs[name].draw(TransformPen(bounds, t))
        x += glyphs[name].width * scale + tracking
    return pen.getCommands(), x - x0 - tracking, bounds.bounds


def gradient(gid: str, stops, x1: float, y1: float, x2: float, y2: float) -> str:
    """One gradient across the whole shape (user space), not one per bar."""
    inner = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1:.1f}" '
            f'y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}">{inner}</linearGradient>')


def bars(x0: float, y0: float, x1: float, y1: float, rows: int, seed: int, fill: str,
         gap_ratio: float = 0.32, split_rate: float = 0.5) -> str:
    """Horizontal bars over a box; some rows break into segments, like speed."""
    rnd = random.Random(seed)
    pitch = (y1 - y0) / rows
    h = pitch * (1 - gap_ratio)
    out = []
    for r in range(rows):
        y = y0 + r * pitch + (pitch - h) / 2
        cuts = [rnd.uniform(0.2, 0.8)] if rnd.random() < split_rate else []
        if cuts and rnd.random() < 0.3:
            cuts.append(min(0.92, cuts[0] + rnd.uniform(0.1, 0.25)))
        edges = [0.0, *cuts, 1.0]
        for a, b in zip(edges, edges[1:]):
            gap = pitch * 0.6 if b < 1.0 else 0
            sx = x0 + a * (x1 - x0)
            sw = (b - a) * (x1 - x0) - gap
            if sw > 0:
                out.append(f'<rect x="{sx:.2f}" y="{y:.2f}" width="{sw:.2f}" height="{h:.2f}" '
                           f'rx="{h / 2.4:.2f}" fill="{fill}"/>')
    return "".join(out)


def trails(x: float, y0: float, y1: float, rows: int, direction: int, seed: int,
           color: str, length: float, gap_ratio: float = 0.32, every: float = 0.5) -> str:
    """Dashes leaving the shape on some bar rows, fading with distance."""
    rnd = random.Random(seed)
    pitch = (y1 - y0) / rows
    h = pitch * (1 - gap_ratio)
    out = []
    for r in range(rows):
        if rnd.random() > every:
            continue
        y = y0 + r * pitch + (pitch - h) / 2
        n = rnd.choice((2, 3, 4))
        seg = length / (n * 1.9) * rnd.uniform(0.8, 1.2)
        for i in range(n):
            sx = x + direction * (i * seg * 1.9 + seg * 0.5)
            if direction < 0:
                sx -= seg
            out.append(f'<rect x="{sx:.2f}" y="{y:.2f}" width="{seg:.2f}" height="{h:.2f}" '
                       f'rx="{h / 3:.2f}" fill="{color}" opacity="{0.9 - i * 0.22:.2f}"/>')
    return "".join(out)


def wordmark_svg(font: TTFont, name: str, palette: dict, mark: str | None = None) -> str:
    """The name, slanted and barred; with ``mark`` (the traced S's SVG) in front."""
    base, suffix = NAMES[name]
    size = 100
    x = 0.0
    defs, parts, front = [], [], ""
    left = -6.0
    if mark:
        vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', mark).group(1).split()]
        body = re.sub(r"^<svg[^>]*>|</svg>\s*$", "", mark.strip())
        mh = 104.0                                   # a little taller than the capitals
        mw = mh * vb[2] / vb[3]
        front = (f'<svg x="0" y="{-70 - (mh - 70) / 2:.1f}" width="{mw:.1f}" height="{mh:.1f}" '
                 f'viewBox="{" ".join(f"{v:g}" for v in vb)}">{body}</svg>')
        x = mw + 18
    d1, adv1, b1 = outline(font, base, x, 0, size, tracking=1.0)
    d2, _, b2 = outline(font, suffix, x + adv1 + 4, 0, size, tracking=1.0)
    top = min(b1[1], b2[1])
    bottom = max(b1[3], b2[3])
    defs.append(gradient("g", palette["main"], b1[0], top, b1[2], bottom))
    defs.append(gradient("v", palette["suffix"], b2[0], top, b2[2], bottom))
    defs.append(f'<clipPath id="b"><path d="{d1}"/></clipPath>')
    defs.append(f'<clipPath id="s"><path d="{d2}"/></clipPath>')
    rows = 12
    pitch = (0.0 - top) / 10                 # ten rows over the capital height
    letters = (f'<g clip-path="url(#b)">'
               f'{bars(b1[0] - 2, top, b1[2] + 2, top + pitch * rows, rows, 11, "url(#g)", 0.3, 0.35)}</g>'
               f'<g clip-path="url(#s)">'
               f'{bars(b2[0] - 2, top, b2[2] + 2, top + pitch * rows, rows, 13, "url(#v)", 0.3, 0.35)}</g>'
               f'{trails(b2[2] + 2, top, top + pitch * 5, 5, 1, 17, palette["trail_suffix"], 54, 0.3, 0.7)}')
    # slant about the baseline: the tops lean right like the S
    parts.append(f'<g transform="skewX({SLANT})">{letters}</g>')
    lean = math.tan(math.radians(-SLANT)) * -top
    vb_top = (min(top, -70 - (104 - 70) / 2) if mark else top) - 8
    vb_bottom = (max(bottom, -70 + (104 + 70) / 2) if mark else bottom) + 8
    width = b2[2] + lean + 66 - left
    label = base + suffix
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.1f} {vb_top:.1f} {width:.1f} '
            f'{vb_bottom - vb_top:.1f}" role="img" aria-label="{label}"><title>{label}</title>'
            f'<defs>{"".join(defs)}</defs>{front}{"".join(parts)}</svg>')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--font", required=True, help="Montserrat variable font (OFL)")
    ap.add_argument("--mark", required=True, help="the S traced by trace_s.py")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    font = load_font(a.font)
    mark = Path(a.mark).read_text(encoding="utf-8")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for theme, palette in PALETTES.items():
        tail = "" if theme == "dark" else "-light"
        for name in NAMES:
            (out / f"wordmark-{name}{tail}.svg").write_text(
                wordmark_svg(font, name, palette) + "\n", encoding="utf-8")
            (out / f"lockup-{name}{tail}.svg").write_text(
                wordmark_svg(font, name, palette, mark) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
