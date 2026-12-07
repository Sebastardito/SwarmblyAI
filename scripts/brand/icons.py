"""Outline icons for the helix devices (chip, server, monitor, cube) in a
64-unit box, drawn as strokes with a soft halo, like the art's glowing icons."""


def _g(color, body, width=2.2):
    halo = (f'<g fill="none" stroke="{color}" stroke-width="{width * 3.2:.1f}" stroke-opacity=".16" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</g>')
    line = (f'<g fill="none" stroke="{color}" stroke-width="{width:.1f}" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</g>')
    return halo + line


def chip(color):
    pins = []
    for i in range(6):
        t = 17 + i * 6
        pins += [f"M{t} 6v6", f"M{t} 52v6", f"M6 {t}h6", f"M52 {t}h6"]
    body = (f'<rect x="12" y="12" width="40" height="40" rx="4"/>'
            f'<rect x="21" y="21" width="22" height="22" rx="2"/>'
            f'<path d="{" ".join(pins)}"/>')
    return _g(color, body) + f'<rect x="24" y="24" width="16" height="16" rx="1.5" fill="{color}" fill-opacity=".22"/>'


def server(color):
    body = ('<path d="M14 18 L24 10 H52 L42 18 Z"/>'          # top
            '<path d="M42 18 L52 10 V48 L42 56 Z"/>'           # side
            '<rect x="14" y="18" width="28" height="38" rx="1.5"/>'
            '<path d="M18 26h20 M18 36h20 M18 46h20"/>'
            '<path d="M47 22v4 M47 32v4 M47 42v4"/>')
    leds = "".join(f'<circle cx="{x}" cy="{y}" r="1.6" fill="{color}"/>'
                   for x, y in ((35, 30), (35, 40), (35, 50)))
    return _g(color, body) + leds


def monitor(color):
    body = ('<rect x="10" y="10" width="44" height="30" rx="2"/>'
            '<rect x="15" y="15" width="34" height="20" rx="1"/>'
            '<path d="M19 21h16 M19 26h22 M19 31h12"/>'
            '<path d="M28 40 L26 46 H38 L36 40"/>'
            '<path d="M8 50 L14 46 H56 L50 54 H8 Z"/>')
    return _g(color, body) + f'<rect x="15" y="15" width="34" height="20" rx="1" fill="{color}" fill-opacity=".18"/>'


def cube(color):
    body = ('<path d="M32 8 L54 18 V40 L32 50 L10 40 V18 Z"/>'
            '<path d="M10 18 L32 28 L54 18 M32 28 V50"/>'
            '<path d="M8 52 L32 60 L58 50"/>')
    return _g(color, body) + f'<path d="M32 28 L54 18 V40 L32 50 Z" fill="{color}" fill-opacity=".16"/>'


ICONS = {"chip": chip, "server": server, "monitor": monitor, "cube": cube}


def place(kind, color, x0, y0, x1, y1):
    """The icon fitted to a device's box on the art."""
    sx, sy = (x1 - x0) / 64.0, (y1 - y0) / 64.0
    return (f'<g class="device {kind}" transform="translate({x0:.1f} {y0:.1f}) scale({sx:.3f} {sy:.3f})">'
            f'{ICONS[kind](color)}</g>')
