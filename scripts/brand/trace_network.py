"""The helix network of the art as vector layers: nodes found as bright blobs,
links found by sampling the image between them.  Positions, sizes and colours
come from the source image; the devices are drawn by icons.py at the boxes
measured below (traced devices were blurred glows).

    python trace_network.py art.png network-traced.svg
"""
import json, sys
import numpy as np, cv2

src, out = sys.argv[1], sys.argv[2]
im = cv2.imread(src)
rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(np.float32)
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
H, S, V = [hsv[..., i].astype(np.float32) for i in range(3)]
Smask = ((H >= 55) & (H <= 108) & (S >= 60) & (V >= 60)).astype(np.uint8)
Smask = cv2.dilate(Smask, np.ones((9, 9), np.uint8), 1) > 0
purple = (H >= 118) & (H <= 165) & (S >= 45)
orange = (H >= 3) & (H <= 30) & (S >= 55)
hue_ok = (purple | orange) & ~Smask

# measured on the source (1254 px): the bright devices of the helix
DEVICES = [(797, 88, 852, 148), (893, 48, 940, 92), (967, 72, 1035, 138), (1158, 28, 1228, 96),
           (1150, 195, 1218, 265), (1000, 225, 1072, 292), (996, 462, 1066, 532), (942, 590, 1010, 655),
           (288, 588, 348, 662), (150, 700, 242, 768), (265, 885, 348, 962), (28, 970, 102, 1045),
           (482, 1005, 560, 1072), (248, 1092, 332, 1162), (2, 1148, 72, 1218)]





# --- nodes ----------------------------------------------------------------------
params = cv2.SimpleBlobDetector_Params()
params.filterByColor = True; params.blobColor = 255
params.minThreshold = 120; params.maxThreshold = 255; params.thresholdStep = 15
params.filterByArea = True; params.minArea = 6; params.maxArea = 160
params.filterByCircularity = True; params.minCircularity = 0.55
params.filterByInertia = False; params.filterByConvexity = False
Vm = V.copy(); Vm[~(hue_ok | ((V > 200) & ~Smask))] = 0
kps = cv2.SimpleBlobDetector_create(params).detect(Vm.astype(np.uint8))


def in_device(x, y, pad=4):
    return any(a - pad <= x <= c + pad and b - pad <= y <= d + pad for a, b, c, d in DEVICES)


nodes = []
for k in kps:
    x, y = k.pt
    if in_device(x, y):
        continue
    r = max(1.6, min(k.size / 2.6, 5.5))
    yy, xx = int(round(y)), int(round(x))
    patch = rgb[max(yy - 3, 0):yy + 4, max(xx - 3, 0):xx + 4].reshape(-1, 3)
    hp = H[max(yy - 4, 0):yy + 5, max(xx - 4, 0):xx + 5]
    orange_share = ((hp >= 3) & (hp <= 30)).mean()
    nodes.append((x, y, r, "o" if orange_share > 0.4 else "p", patch.mean(0)))

# --- links ----------------------------------------------------------------------
Vb = cv2.GaussianBlur(V, (0, 0), 0.8)
bgv = cv2.morphologyEx(Vb, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
ridge = np.clip(Vb - bgv, 0, 255)
ridge[Smask] = 0
anchors = [(x, y) for x, y, *_ in nodes]
anchors += [((a + c) / 2, (b + d) / 2) for a, b, c, d in DEVICES]
n_nodes = len(nodes)


def clip_to_device(p, q, idx):
    """Shorten the end of p→q that sits at a device centre to the device's edge."""
    a, b, c, d = DEVICES[idx - n_nodes]
    hx, hy = (c - a) / 2 + 2, (d - b) / 2 + 2
    cx, cy = p
    dx, dy = q[0] - cx, q[1] - cy
    t = min(hx / abs(dx) if dx else 1e9, hy / abs(dy) if dy else 1e9)
    return (cx + dx * t, cy + dy * t)


links = []
for i in range(len(anchors)):
    for j in range(i + 1, len(anchors)):
        (x1, y1), (x2, y2) = anchors[i], anchors[j]
        L = np.hypot(x2 - x1, y2 - y1)
        if L < 14 or L > 320:
            continue
        ts = np.linspace(0.12, 0.88, max(int(L / 2), 8))
        px, py = x1 + (x2 - x1) * ts, y1 + (y2 - y1) * ts
        inside_dev = np.array([in_device(a, b, 1) for a, b in zip(px, py)])
        vals = []
        for a, b, skip in zip(px, py, inside_dev):
            if skip:
                continue
            ia, ib = int(round(a)), int(round(b))
            vals.append(ridge[max(ib - 1, 0):ib + 2, max(ia - 1, 0):ia + 2].max())
        if len(vals) < 5:
            continue
        vals = np.array(vals)
        if (vals > 9).mean() < 0.74 or np.median(vals) < 13:
            continue
        # another anchor sitting on the segment: the link is two links
        if any(k not in (i, j) and abs((x2 - x1) * (y1 - ay) - (x1 - ax) * (y2 - y1)) / L < 3.5
               and min(x1, x2) - 2 < ax < max(x1, x2) + 2 and min(y1, y2) - 2 < ay < max(y1, y2) + 2
               for k, (ax, ay) in enumerate(anchors)):
            continue
        hs = [H[int(round(b)), int(round(a))] for a, b in zip(px, py)]
        orange_share = np.mean([(3 <= h <= 30) for h in hs])
        p, q = (x1, y1), (x2, y2)
        if i >= n_nodes:
            p = clip_to_device(p, q, i)
        if j >= n_nodes:
            q = clip_to_device(q, p, j)
        width = float(np.clip(np.median(vals) / 40, 0.7, 2.6))
        links.append((p, q, width, "o" if orange_share > 0.5 else "p", float(np.median(vals))))

# near-parallel links from one anchor: keep the shorter (the long one doubles
# a chain of shorter links along the same strand)
def _angle(p, q):
    return np.degrees(np.arctan2(q[1] - p[1], q[0] - p[0]))


def _len(l):
    return np.hypot(l[1][0] - l[0][0], l[1][1] - l[0][1])


kept = []
for l in sorted(links, key=_len):
    redundant = False
    for k in kept:
        for a in (l[0], l[1]):
            for b in (k[0], k[1]):
                if np.hypot(a[0] - b[0], a[1] - b[1]) < 3:
                    oa = l[1] if a is l[0] else l[0]
                    ob = k[1] if b is k[0] else k[0]
                    d = abs((_angle(a, oa) - _angle(b, ob) + 180) % 360 - 180)
                    if d < 9:
                        redundant = True
    if not redundant:
        kept.append(l)
links = kept

ORANGE, PURPLE = "#ff9a3c", "#9b6bff"
link_svg = []
for (p, q, w, kind, strength) in sorted(links, key=lambda l: l[4]):
    op = float(np.clip(0.35 + strength / 160, 0.4, 0.95))
    link_svg.append(f'<line x1="{p[0]:.1f}" y1="{p[1]:.1f}" x2="{q[0]:.1f}" y2="{q[1]:.1f}" '
                    f'stroke="{ORANGE if kind == "o" else PURPLE}" stroke-width="{w:.2f}" '
                    f'stroke-opacity="{op:.2f}"/>')
node_svg = []
for x, y, r, kind, c in nodes:
    base = ORANGE if kind == "o" else PURPLE
    node_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 2.4:.1f}" fill="{base}" fill-opacity=".22"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{base}"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 0.45:.1f}" fill="#fff" fill-opacity=".85"/>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1254 1254">'
       f'<g id="links" stroke-linecap="round">{"".join(link_svg)}</g>'
       f'<g id="nodes">{"".join(node_svg)}</g></svg>')
open(out, "w").write(svg)
json.dump({"nodes": len(nodes), "links": len(links), "devices": len(DEVICES)}, sys.stdout)
