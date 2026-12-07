# Swarmbly brand

The mark is an **S made of horizontal bars**: work split into fragments that
travel and come back together. The bars run from cyan through green to blue,
and a few rows leave short dashes behind, like motion. The project art
(`art.jpg`) puts the S at the centre of a network of computers drawn in
**violet and orange**; the name suffixes (AI, App, LCE, Core) take those two
colours.

| File | Use |
|---|---|
| `mark.svg`, `mark-light.svg` | the S, from 48 px up |
| `mark-small.svg`, `mark-small-light.svg` | 16–32 px: fewer, thicker bars, no dashes (favicon, sidebar) |
| `wordmark-<name>.svg` | the name alone: `swarmblyai`, `swarmblyapp`, `swarmblylce`, `swarmblycore` |
| `lockup-<name>.svg` | the S followed by the name |
| `art.jpg` | the project art |

Files without `-light` are for a dark ground; `-light` ones use deeper colours
for a white ground.

## Colours

| Role | Dark ground | Light ground |
|---|---|---|
| Ground | `#07081a` | `#f3f4fa` |
| Bars, cyan → green → blue | `#22d3f2` → `#2fe39a` → `#2b8ef5` | `#0a95b8` → `#0f9e5e` → `#1764c8` |
| Network, violet → orange | `#8b5cf6` → `#ff9a3c` | `#6d3ee0` → `#d96a0b` |

## Making the files

The SVGs are plain paths, with no font or script inside. They are generated
by `scripts/brand/make_brand.py` from Montserrat ExtraBold (SIL Open Font
License 1.1); the output is deterministic:

    python scripts/brand/make_brand.py --font Montserrat[wght].ttf --out docs/brand
