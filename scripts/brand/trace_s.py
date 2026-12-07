"""The S of the art as clean vector bars: each bar's outline from the pixels
(traced at 4x), filled with a gradient sampled from the bar itself (left,
middle, right).  Keeps the art's slant, segments and motion dashes.

    python trace_s.py art.png mark.svg [--min-area 40]

``--min-area`` (source pixels) leaves out small pieces: 40 drops the dashes
for a mark used at 16-32 px."""
import numpy as np, cv2, sys
src, out = sys.argv[1], sys.argv[2]
MIN_AREA = int(sys.argv[sys.argv.index('--min-area') + 1]) if '--min-area' in sys.argv else 12
SCALE = 4
im = cv2.resize(cv2.imread(src), None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
H, S, V = [hsv[..., i].astype(int) for i in range(3)]
m = ((H >= 55) & (H <= 108) & (S >= 85) & (V >= 85)).astype(np.uint8)
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(float)

def hexc(c):
    c = np.clip(c, 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(c)

shapes, grads = [], []
xs, ys = [], []
for i in range(1, n):
    x, y, w, h, a = stats[i]
    if a < MIN_AREA * SCALE * SCALE:
        continue
    comp = (lab == i).astype(np.uint8)
    cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    poly = cv2.approxPolyDP(c, 0.55 * SCALE, True).reshape(-1, 2) / SCALE
    if len(poly) < 3:
        continue
    stops = []
    for f in (0.08, 0.5, 0.92):
        cx = int(x + f * (w - 1))
        col = comp[:, max(cx - 2 * SCALE, 0):cx + 2 * SCALE]
        sel = np.nonzero(col)
        if len(sel[0]) == 0:
            continue
        pix = rgb[:, max(cx - 2 * SCALE, 0):cx + 2 * SCALE][sel]
        # the brightest half: the bar's face, not its anti-aliased edge
        L = pix.max(1)
        pix = pix[L >= np.median(L)]
        stops.append((f, hexc(pix.mean(0))))
    gid = f"g{i}"
    grads.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x / SCALE:.1f}" y1="0" '
                 f'x2="{(x + w) / SCALE:.1f}" y2="0">' + "".join(f'<stop offset="{f:.2f}" stop-color="{c}"/>'
                                                   for f, c in stops) + "</linearGradient>")
    d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in poly) + "Z"
    shapes.append(f'<path d="{d}" fill="url(#{gid})"/>')
    xs += [x / SCALE, (x + w) / SCALE]; ys += [y / SCALE, (y + h) / SCALE]
pad = 6
x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}" role="img" '
       f'aria-label="Swarmbly"><title>Swarmbly</title><defs>{"".join(grads)}</defs>'
       f'<g>{"".join(shapes)}</g></svg>')
open(out, "w").write(svg)
print(len(shapes), "shapes", len(svg), "bytes", (x0, y0, x1 - x0, y1 - y0))
