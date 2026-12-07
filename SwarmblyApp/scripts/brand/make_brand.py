#!/usr/bin/env python3
"""Build Swarmbly's mark and wordmarks as plain SVG (no fonts, no scripts).

The style follows the project art (December 2026): an "S" made of horizontal
bars with a cyan → green → blue gradient and short motion dashes; the network
around it is violet and orange, which the name suffixes (AI, App, LCE, Core)
take.  Letter outlines come from Montserrat ExtraBold (SIL Open Font License);
pass the variable font file:

    python scripts/brand/make_brand.py --font Montserrat[wght].ttf --out swarmbly_app/web/img

Writes, for a dark ground and (``-light``) a light one: mark.svg (the S),
mark-small.svg (fewer, thicker bars for 16–32 px), and wordmark-<name>.svg and
lockup-<name>.svg for SwarmblyAI, SwarmblyApp, SwarmblyLCE and SwarmblyCore.
The output is deterministic.
"""
from __future__ import annotations

import argparse
import random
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


def mark_svg(font: TTFont, palette: dict, small: bool = False) -> str:
    d, _, (bx0, by0, bx1, by1) = outline(font, "S", 0, 0, 100)
    h = by1 - by0
    rows = 7 if small else 17
    gap = 0.26 if small else 0.32
    pad_x = 6 if small else 30
    body = bars(bx0 - 2, by0, bx1 + 2, by1, rows, 7, "url(#g)", gap, 0.0 if small else 0.45)
    extra = "" if small else (
        trails(bx1 - 6, by0, by0 + h * 0.47, 8, 1, 3, palette["trail_main"], 30, gap, 0.6)
        + trails(bx0 + 6, by0 + h * 0.53, by1, 8, -1, 5, palette["trail_low"], 30, gap, 0.6))
    vb = (bx0 - pad_x, by0 - 6, (bx1 - bx0) + 2 * pad_x, h + 12)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:.1f} {vb[1]:.1f} {vb[2]:.1f} '
            f'{vb[3]:.1f}" role="img" aria-label="Swarmbly"><title>Swarmbly</title><defs>'
            f'{gradient("g", palette["main"], bx0, by0, bx1, by1)}'
            f'<clipPath id="c"><path d="{d}"/></clipPath></defs>'
            f'<g clip-path="url(#c)">{body}</g>{extra}</svg>')


def wordmark_svg(font: TTFont, name: str, palette: dict, with_mark: bool = False) -> str:
    base, suffix = NAMES[name]
    size = 100
    x = 0.0
    defs, parts = [], []
    left = -6.0
    top_extra = bottom_extra = 0.0
    if with_mark:
        d, _, (mx0, my0, mx1, my1) = outline(font, "S", 0, 0, 132)
        dx, dy = -mx0, -36 - (my0 + my1) / 2   # centred on the capitals
        mh = my1 - my0
        mtop = my0 + dy
        defs.append(gradient("m", palette["main"], 0, mtop, mx1 - mx0, mtop + mh))
        defs.append(f'<clipPath id="mc"><path transform="translate({dx:.2f} {dy:.2f})" d="{d}"/></clipPath>')
        parts.append(f'<g clip-path="url(#mc)">{bars(-2, mtop, mx1 - mx0 + 2, mtop + mh, 17, 7, "url(#m)")}</g>')
        parts.append(trails(-4, mtop + mh * 0.53, mtop + mh, 8, -1, 5, palette["trail_low"], 26, every=0.55))
        x = mx1 - mx0 + 30
        left = -40.0
        top_extra, bottom_extra = mtop, mtop + mh
    d1, adv1, b1 = outline(font, base, x, 0, size, tracking=1.0)
    d2, _, b2 = outline(font, suffix, x + adv1 + 4, 0, size, tracking=1.0)
    top = min(b1[1], b2[1])
    cap_bottom = 0.0                       # baseline: the bars span the letters' body
    bottom = max(b1[3], b2[3])
    defs.append(gradient("g", palette["main"], b1[0], top, b1[2], bottom))
    defs.append(gradient("v", palette["suffix"], b2[0], top, b2[2], bottom))
    defs.append(f'<clipPath id="b"><path d="{d1}"/></clipPath>')
    defs.append(f'<clipPath id="s"><path d="{d2}"/></clipPath>')
    rows = 12
    pitch = (cap_bottom - top) / 10          # ten rows over the capital height
    parts.append(f'<g clip-path="url(#b)">'
                 f'{bars(b1[0] - 2, top, b1[2] + 2, top + pitch * rows, rows, 11, "url(#g)", 0.3, 0.35)}</g>')
    parts.append(f'<g clip-path="url(#s)">'
                 f'{bars(b2[0] - 2, top, b2[2] + 2, top + pitch * rows, rows, 13, "url(#v)", 0.3, 0.35)}</g>')
    parts.append(trails(b2[2] + 2, top, top + pitch * 5, 5, 1, 17, palette["trail_suffix"], 54, 0.3, 0.7))
    vb_top = min(top, top_extra) - 8
    vb_bottom = max(bottom, bottom_extra) + 8
    width = b2[2] + 64 - left
    label = base + suffix
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.1f} {vb_top:.1f} {width:.1f} '
            f'{vb_bottom - vb_top:.1f}" role="img" aria-label="{label}"><title>{label}</title>'
            f'<defs>{"".join(defs)}</defs>{"".join(parts)}</svg>')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--font", required=True, help="Montserrat variable font (OFL)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    font = load_font(a.font)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for theme, palette in PALETTES.items():
        tail = "" if theme == "dark" else "-light"
        (out / f"mark{tail}.svg").write_text(mark_svg(font, palette) + "\n", encoding="utf-8")
        (out / f"mark-small{tail}.svg").write_text(mark_svg(font, palette, small=True) + "\n",
                                                  encoding="utf-8")
        for name in NAMES:
            (out / f"wordmark-{name}{tail}.svg").write_text(
                wordmark_svg(font, name, palette) + "\n", encoding="utf-8")
            (out / f"lockup-{name}{tail}.svg").write_text(
                wordmark_svg(font, name, palette, True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
