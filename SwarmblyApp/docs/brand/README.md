# Swarmbly brand

The art (`art-original.jpg`) shows a **slanted S made of horizontal bars**
that run cyan → green → blue and leave short motion dashes. Behind it, a
**double helix** of computers and devices, one strand orange and one violet,
crosses the S like DNA. Every file here is that art without its ground, so it
can sit on any background.

| File | What it is |
|---|---|
| `art.svg`, `art-light.svg` | the whole art in vector form: rings, the two strands, links, nodes, devices and the S. `-light` has deeper colours for a white ground |
| `art.png`, `art-light.png` | the same, 1600 px, transparent |
| `mark.svg` | the S alone, traced from the art (bars, slant and dashes) |
| `mark-small.svg` | the S without the dashes, for 16–32 px (favicon, sidebar) |
| `network.svg`, `network-light.svg` | the helix without the S, to arrange around other content |
| `devices/<kind>-<colour>.svg` | each device icon alone: chip, server, monitor, cube; orange, violet, pink |
| `wordmark-<name>.svg` | the name, slanted like the S and made of the same bars: `swarmblyai`, `swarmblyapp`, `swarmblylce`, `swarmblycore` |
| `lockup-<name>.svg` | the S followed by the name |

Wordmarks and lockups without `-light` are for a dark ground. The S keeps the
art's own colours and reads on both.

## Colours

| Role | Dark ground | Light ground |
|---|---|---|
| The S, cyan → green → blue | sampled from the art, bar by bar | the same |
| Strand and devices, orange | `#ff9a3c` | `#e0700a` |
| Strand and devices, violet | `#9b6bff` | `#6a3be0` |
| Devices, pink | `#e98cff` | `#b44fd8` |
| Name suffix, violet → orange | `#8b5cf6` → `#ff9a3c` | `#6d3ee0` → `#d96a0b` |

## How the files are made

All SVGs are plain paths and strokes, with no fonts, images or scripts inside.
The scripts are in `scripts/brand/` and need OpenCV, NumPy and fontTools:

1. `trace_s.py art-original.jpg mark.svg` traces each bar of the S at four
   times the resolution and fills it with a gradient sampled from that bar.
   With `--min-area 60` it leaves out the dashes, which gives `mark-small.svg`.
2. `trace_network.py art-original.jpg network-traced.svg` finds the bright
   nodes and keeps a link between two nodes only where the image shows a line
   between them.
3. `compose_art.py mark.svg network-traced.svg .` adds the dashed rings and
   the two strands, which pass through the devices and behind the S. It also
   draws the devices as clean icons, because in the art they are blurred
   glows. It writes `art*.svg`, `network*.svg` and `devices/`.
4. `make_brand.py --font Montserrat[wght].ttf --mark mark.svg --out .`
   writes the wordmarks and lockups. The letters are Montserrat ExtraBold
   (SIL Open Font License 1.1), slanted 11°.

The positions of the devices, rings and strands were measured on the art and
are written at the top of `trace_network.py` and `compose_art.py`. Move them
there to rearrange the composition.
