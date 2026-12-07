"""The art without its ground: rings, strands, links, nodes, devices and the S.

    python compose_art.py s.svg network-traced.svg out-dir

Writes art.svg (everything, transparent), network.svg (everything but the S)
and devices/<kind>-<colour>.svg (each icon alone, for arranging)."""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from icons import ICONS, place

ORANGE, PURPLE, PINK = "#ff9a3c", "#9b6bff", "#e98cff"
# (box measured on the 1254 px source, kind, colour)
DEVICES = [((797, 88, 852, 148), "server", PURPLE), ((893, 48, 940, 92), "monitor", PURPLE),
           ((967, 72, 1035, 138), "chip", PURPLE), ((1158, 28, 1228, 96), "chip", ORANGE),
           ((1150, 195, 1218, 265), "server", ORANGE), ((1000, 225, 1072, 292), "chip", PINK),
           ((996, 462, 1066, 532), "chip", PURPLE), ((942, 590, 1010, 655), "server", PURPLE),
           ((288, 588, 348, 662), "server", ORANGE), ((150, 700, 242, 768), "monitor", ORANGE),
           ((265, 885, 348, 962), "chip", PINK), ((28, 970, 102, 1045), "server", ORANGE),
           ((482, 1005, 560, 1072), "cube", PURPLE), ((248, 1092, 332, 1162), "chip", ORANGE),
           ((2, 1148, 72, 1218), "chip", ORANGE)]
# the two strands, through the devices and the densest glow of each colour;
# both pass behind the S
STRANDS = {
    "#ff9a3c": [(30, 1220), (40, 1180), (65, 1007), (110, 880), (196, 734), (318, 625), (470, 560),
                (700, 500), (900, 430), (1060, 330), (1184, 230), (1196, 110), (1205, 20)],
    "#9b6bff": [(230, 1254), (330, 1170), (450, 1090), (521, 1038), (640, 960), (800, 820),
                (953, 640), (1031, 497), (1045, 380), (1036, 258), (1001, 105), (930, 45), (860, 20)],
}


def spline(pts, steps=10):
    """Catmull-Rom through the points, as a polyline."""
    import numpy as np
    p = np.array([pts[0], *pts, pts[-1]], dtype=float)
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-2])
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in out)


STRAND_SVG = "".join(
    f'<path d="{spline(pts)}" fill="none" stroke="{c}" stroke-width="12" stroke-opacity=".13" '
    f'stroke-linecap="round"/><path d="{spline(pts)}" fill="none" stroke="{c}" stroke-width="2.6" '
    f'stroke-opacity=".85" stroke-linecap="round"/>' for c, pts in STRANDS.items())

RINGS = ((615, 605), [(370, "3 11", .30), (440, "16 10", .34), (515, "2 13", .26)])


def inner(svg):
    return re.sub(r"^<svg[^>]*>|</svg>\s*$", "", svg.strip())


s_path, net_path, out_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
net = open(net_path).read()
links = re.search(r'<g id="links".*?</g>', net, re.S).group(0)
nodes = re.search(r'<g id="nodes">.*?</g>', net, re.S).group(0)
s_svg = open(s_path).read()
s_defs = re.search(r"<defs>.*?</defs>", s_svg, re.S).group(0)
s_body = re.search(r"</defs>(.*)</svg>", s_svg, re.S).group(1)
(cx, cy), rings = RINGS
ring_svg = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#6f6cf2" '
                   f'stroke-width="1.4" stroke-dasharray="{d}" stroke-opacity="{o}"/>' for r, d, o in rings)
devs = "".join(place(k, c, *box) for box, k, c in DEVICES)
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1254 1254" role="img" '
       f'aria-label="Swarmbly: the S over a helix network of computers">'
       f'<title>Swarmbly</title>{s_defs}'
       f'<g id="rings">{ring_svg}</g><g id="strands">{STRAND_SVG}</g>{links}{nodes}<g id="devices">{devs}</g>'
       f'<g id="s">{s_body}</g></svg>')
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "art.svg").write_text(svg + "\n", encoding="utf-8")


def for_light(text: str) -> str:
    """Deeper colours and stronger lines for a white ground."""
    for a, b in ((ORANGE, "#e0700a"), (PURPLE, "#6a3be0"), (PINK, "#b44fd8"), ("#6f6cf2", "#5a57d8")):
        text = text.replace(a, b)
    text = re.sub(r'stroke-opacity="(0?\.\d+)"',
                  lambda m: f'stroke-opacity="{min(1.0, float(m.group(1)) + 0.18):.2f}"', text)
    return re.sub(r'fill-opacity="(0?\.\d+)"',
                  lambda m: f'fill-opacity="{min(1.0, float(m.group(1)) + 0.1):.2f}"', text)


(out_dir / "art-light.svg").write_text(for_light(svg) + "\n", encoding="utf-8")
network = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1254 1254" role="img" '
           f'aria-label="Swarmbly network"><g id="rings">{ring_svg}</g><g id="strands">{STRAND_SVG}</g>'
           f'{links}{nodes}<g id="devices">{devs}</g></svg>')
(out_dir / "network.svg").write_text(network + "\n", encoding="utf-8")
(out_dir / "network-light.svg").write_text(for_light(network) + "\n", encoding="utf-8")
(out_dir / "devices").mkdir(exist_ok=True)
for kind, draw in ICONS.items():
    for name, colour in (("orange", ORANGE), ("violet", PURPLE), ("pink", PINK)):
        (out_dir / "devices" / f"{kind}-{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">{draw(colour)}</svg>\n',
            encoding="utf-8")
print("art.svg", len(svg), "bytes; network.svg", len(network), "bytes")
