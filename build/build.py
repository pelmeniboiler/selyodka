#!/usr/bin/env python3
"""Build Selyodka from its pixel sources.

    python3 build/build.py            -> dist/Selyodka.ttf, dist/Selyodka.woff2

Every glyph in sources/*.txt is a grid of pixels:

    @ name U+0041 [U+....]          a glyph, the code points it answers to (none: unmapped)
    @ name U+00C1 = A + acute       a glyph built from others (see COMPOSE below)
     ..#..                          a row ('#' ink, '.' empty); the grid's width is the advance
    _..#..                          '_' marks the row that sits on the baseline

One pixel is 50 units; the em is 24 pixels (1200 units). The outlines are the
pixels' outer edges, merged, so the font is crisp at 24, 48, 72 px…
"""
import re, sys
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.misc.timeTools import timestampFromString
from fontTools.ttLib.tables import ttProgram

ROOT = Path(__file__).resolve().parent.parent
PX = 50
UPM = 24 * PX
ASCENT, DESCENT = 20, 4          # pixels above and below the baseline: a 24-pixel line
VERSION = "2.000"
RELEASED = "Thu Dec 10 00:00:00 2026"   # head.created / modified

FAMILY = "Selyodka"
NAMES = {
    0: "Selyodka by Wendy, 2022; repaired and extended 2026. Dedicated to the public domain (CC0 1.0).",
    1: FAMILY, 2: "Regular", 3: f"{VERSION};NONE;Selyodka-Regular", 4: f"{FAMILY} Regular",
    5: f"Version {VERSION}", 6: "Selyodka-Regular",
    9: "Wendy (Latin, 2022); Claude (repairs, Cyrillic, Hebrew, Graflect, accents, 2026)",
    10: "A pixel serif, 24 pixels to the em. Latin, Cyrillic, Hebrew and Graflect.",
    11: "https://pelmeniboiler.github.io/",
    13: "CC0 1.0 Universal: no rights reserved. Use it for anything.",
    14: "https://creativecommons.org/publicdomain/zero/1.0/",
}


def load(paths):
    glyphs = {}
    order = []
    for path in paths:
        cur = None
        for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("#!") or line.startswith("//"):
                continue
            if line.startswith("@"):
                head, _, recipe = line[1:].partition("=")
                parts = head.split()
                name = parts[0]
                if name in glyphs:
                    sys.exit(f"{path.name}:{ln}: {name} drawn twice")
                cps = [int(p[2:], 16) for p in parts[1:] if p.startswith("U+")]
                cur = {"name": name, "cps": cps, "rows": [], "recipe": recipe.strip(), "where": f"{path.name}:{ln}"}
                glyphs[name] = cur
                order.append(name)
            elif cur is not None and line and line[0] in " _" and set(line[1:]) <= set(".#") and len(line) > 1:
                cur["rows"].append(line)
            elif line.strip() and cur is not None and not line.startswith("#"):
                sys.exit(f"{path.name}:{ln}: can't read {line!r}")
    return glyphs, order


def bitmap(g):
    """-> (set of (x, y) pixels with y=0 the row on the baseline, advance)"""
    rows = g["rows"]
    if not rows:
        return set(), 0
    widths = {len(r) - 1 for r in rows}
    if len(widths) != 1:
        sys.exit(f"{g['where']}: rows of different widths in {g['name']}")
    base = [i for i, r in enumerate(rows) if r[0] == "_"]
    if len(base) != 1:
        sys.exit(f"{g['where']}: {g['name']} needs exactly one '_' row")
    b = base[0]
    px = {(x, b - i) for i, r in enumerate(rows) for x, ch in enumerate(r[1:]) if ch == "#"}
    return px, widths.pop()


# ---- composition: "@ Aacute U+00C1 = A + acute". Marks are drawn where they sit over a lowercase
# letter (x-height 7); over a taller base they rise with its top. Marks named *below are drawn
# under the baseline and stay there. Each mark is centred on the base's ink; "mark@dx" nudges it
# sideways, "mark@dx,dy" places it exactly.
XTOP = 6  # top row of the x-height
def compose(glyphs, g, cache):
    terms = [t.strip() for t in g["recipe"].split("+")]
    base_px, adv = resolve(glyphs, terms[0], cache)
    px = set(base_px)
    for t in terms[1:]:
        name, _, where = t.partition("@")
        mpx, _ = resolve(glyphs, name, cache)
        if not mpx:
            continue
        nudge = [int(v) for v in where.split(",")] if where else []
        if len(nudge) == 2:
            dx, dy = nudge
        else:
            bx0 = min(x for x, y in base_px); bx1 = max(x for x, y in base_px)
            mx0 = min(x for x, y in mpx); mx1 = max(x for x, y in mpx)
            dx = (bx0 + bx1 - mx0 - mx1 + 1) // 2 + (nudge[0] if nudge else 0)
            below = name.split(".")[0] in ("cedilla", "ogonek") or name.endswith("below")
            dy = 0 if below else max(y for x, y in base_px) - XTOP
        px |= {(x + dx, y + dy) for x, y in mpx}
    return px, adv


def resolve(glyphs, name, cache):
    if name in cache:
        return cache[name]
    if name not in glyphs:
        sys.exit(f"unknown glyph {name!r}")
    g = glyphs[name]
    if g["recipe"]:
        r = compose(glyphs, g, cache)
    else:
        r = bitmap(g)
    cache[name] = r
    return r


def outline(px):
    """Trace the union of unit squares into clockwise outer / counter-clockwise inner contours."""
    edges = {}
    def add(a, b):
        if (b, a) in edges:
            del edges[(b, a)]
        else:
            edges[(a, b)] = True
    for x, y in px:
        # clockwise in y-up coordinates: up the left side, along the top, down the right
        add((x, y), (x, y + 1)); add((x, y + 1), (x + 1, y + 1))
        add((x + 1, y + 1), (x + 1, y)); add((x + 1, y), (x, y))
    out = {}
    for a, b in edges:
        out.setdefault(a, []).append(b)
    contours = []
    while out:
        start = next(iter(out))
        first = out[start].pop()
        if not out[start]:
            del out[start]
        pts = [start, first]; prev, cur = start, first
        while True:
            nxt = out[cur]
            if len(nxt) == 1:
                b = nxt.pop()
            else:
                # two ways on at a pixel's corner: turn so that diagonal pixels stay apart (turn right)
                d_in = (cur[0] - prev[0], cur[1] - prev[1])
                right = (d_in[1], -d_in[0])
                b = next((n for n in nxt if (n[0] - cur[0], n[1] - cur[1]) == right), nxt[0])
                nxt.remove(b)
            if not nxt:
                del out[cur]
            prev, cur = cur, b
            if cur == start:
                break
            pts.append(cur)
        # drop points in the middle of straight runs
        clean = []
        n = len(pts)
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) != 0:
                clean.append(b)
        contours.append(clean)
    return contours


def main():
    srcs = sorted((ROOT / "sources").glob("*.txt"))
    glyphs, order = load(srcs)
    cache = {}
    order = [".notdef", "space"] + [n for n in order if n not in (".notdef", "space")]
    cmap, glyf, hmtx = {}, {}, {}
    for name in order:
        px, adv = resolve(glyphs, name, cache)
        pen = TTGlyphPen(None)
        for c in outline(px):
            pen.moveTo((c[0][0] * PX, c[0][1] * PX))
            for p in c[1:]:
                pen.lineTo((p[0] * PX, p[1] * PX))
            pen.closePath()
        glyf[name] = pen.glyph()
        lsb = min((x for x, y in px), default=0) * PX
        hmtx[name] = (adv * PX, lsb)
        for cp in glyphs[name]["cps"]:
            if cp in cmap:
                sys.exit(f"U+{cp:04X} given to both {cmap[cp]} and {name}")
            cmap[cp] = name
        ys = [y for x, y in px]
        if ys and (max(ys) + 1 > ASCENT or min(ys) < -DESCENT):
            sys.exit(f"{name} reaches past the line ({min(ys)}..{max(ys) + 1}); the line is -{DESCENT}..{ASCENT}")

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(hmtx)
    fb.setupHorizontalHeader(ascent=ASCENT * PX, descent=-DESCENT * PX, lineGap=0)
    fb.setupNameTable({k: v for k, v in NAMES.items() if k != 0} | {"copyright": NAMES[0]}, mac=False)
    xh = max(y for x, y in resolve(glyphs, "x", cache)[0]) + 1
    cap = max(y for x, y in resolve(glyphs, "H", cache)[0]) + 1
    fb.setupOS2(
        version=4, achVendID="NONE", usWeightClass=400, usWidthClass=5, fsType=0,
        fsSelection=0x40 | 0x80,  # REGULAR, USE_TYPO_METRICS
        sTypoAscender=ASCENT * PX, sTypoDescender=-DESCENT * PX, sTypoLineGap=0,
        usWinAscent=ASCENT * PX, usWinDescent=DESCENT * PX,
        sxHeight=xh * PX, sCapHeight=cap * PX,
        ySubscriptXSize=600, ySubscriptYSize=600, ySubscriptYOffset=150,
        ySuperscriptXSize=600, ySuperscriptYSize=600, ySuperscriptYOffset=400,
        yStrikeoutSize=PX, yStrikeoutPosition=4 * PX,
    )
    fb.setupPost(underlinePosition=-2 * PX, underlineThickness=PX)
    font = fb.font
    font["head"].fontRevision = float(VERSION)
    font["head"].flags |= 1 << 3  # integer ppem: keep pixels whole
    # A fixed date, so the same sources always make the same bytes (CI checks dist/ against them).
    stamp = timestampFromString(RELEASED)
    font["head"].created = font["head"].modified = stamp
    # Smart dropout control: thin stems never vanish at small sizes.
    font["prep"] = newTable("prep")
    font["prep"].program = ttProgram.Program()
    font["prep"].program.fromAssembly(["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"])
    font["gasp"] = newTable("gasp")
    font["gasp"].version = 1
    font["gasp"].gaspRange = {0xFFFF: 0x000F}
    # OS/2 code pages and Unicode ranges from the cmap
    font["OS/2"].recalcUnicodeRanges(font)
    font["OS/2"].recalcCodePageRanges(font)
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    font.recalcTimestamp = False
    font.save(out / "Selyodka.ttf")
    font = TTFont(out / "Selyodka.ttf", recalcTimestamp=False)
    font.flavor = "woff2"
    font.save(out / "Selyodka.woff2")
    (out / "Selyodka-LICENSE.txt").write_text((ROOT / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"{len(order)} glyphs, {len(cmap)} characters -> dist/Selyodka.ttf, dist/Selyodka.woff2")


if __name__ == "__main__":
    main()
