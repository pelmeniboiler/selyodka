#!/usr/bin/env python3
"""Build Selyodka from its pixel sources.

    python3 build/build.py            -> dist/: Selyodka and Selyodka Mini, each Regular, Bold, Italic and
                                         Bold Italic, as .ttf and .woff2

Every glyph in sources/*.txt is a grid of pixels:

    @ name U+0041 [U+....]          a glyph, the code points it answers to (none: unmapped)
    @ name U+00C1 = A + acute       a glyph built from others (see COMPOSE below)
    @ name U+05B0 :below            a mark: no width; :class says where it attaches (see MARKS below)
     ..#..                          a row ('#' ink, '.' empty); the grid's width is the advance
    _..#..                          '_' marks the row that sits on the baseline

One pixel is 50 units; the em is 24 pixels (1200 units). The outlines are the
pixels' outer edges, merged, so the font is crisp at 24, 48, 72 px…

Selyodka Mini is drawn again, smaller, for small text: 16 pixels to the em (75 units a pixel), crisp at 16,
32, 48 px. Its grids are in sources-mini/; a glyph built from others (= A + acute) is built from the Mini's
own pieces, so only the base letters and marks are drawn twice.

Bold and italic are made from the same grids. Bold: every stroke one pixel wider (to the right), and every
letter one pixel wider. Italic: the rows step one pixel right every five rows up. A glyph drawn in
sources/bold/ (sources-mini/bold/) is used as it is in the bold, where the rule alone closes a gap.

The OpenType features are sources/features.fea (ligatures, written by hand) and what this
script works out: the 2022 punctuation (ccmp, ss01) and where every mark sits (mark).
"""
import math, re, sys, unicodedata
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.misc.timeTools import timestampFromString
from fontTools.ttLib.tables import ttProgram
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

ROOT = Path(__file__).resolve().parent.parent
UPM = 1200
# What differs between Selyodka and the Mini (set by configure()):
#   PX       units in a pixel            EM        pixels in the em
#   ASCENT   pixels above the baseline that the line keeps; DESCENT: below it. The caps' accents fit in it;
#            the odd taller glyph (Å, the 2022 brackets) reaches over, up to WIN_ASCENT (where Windows clips).
#   XTOP     top row of the x-height     HEBREW_TOP  top row of a Hebrew letter
SIZES = {
    "regular": dict(PX=50, EM=24, ASCENT=18, DESCENT=4, WIN_ASCENT=20, WIN_DESCENT=4, XTOP=6, HEBREW_TOP=10),
    "mini": dict(PX=75, EM=16, ASCENT=12, DESCENT=3, WIN_ASCENT=13, WIN_DESCENT=3, XTOP=4, HEBREW_TOP=6),
}
FAMILIES = {"regular": "Selyodka", "mini": "Selyodka Mini"}
PX, ASCENT, DESCENT, WIN_ASCENT, WIN_DESCENT, XTOP, HEBREW_TOP = 50, 18, 4, 20, 4, 6, 10
BOLD = False
MINI = False
SLOPE = 5                         # italic: one pixel right every SLOPE rows
VERSION = "2.200"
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
                cls = next((p[1:] for p in parts[1:] if p.startswith(":")), None)
                if cls and cls not in MARKS:
                    sys.exit(f"{path.name}:{ln}: no mark class {cls!r}")
                cur = {"name": name, "cps": cps, "cls": cls, "rows": [], "recipe": recipe.strip(), "where": f"{path.name}:{ln}"}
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
            base = name.split(".")[0]
            below = base in ("cedilla", "ogonek", "commaaccent") or base.endswith("below")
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


# ---- marks. A mark glyph has no width; its ink is moved so that its middle column is column 0, and
# it hangs on a letter at that letter's anchor for its class:
#   below   Hebrew points under the letter (drawn 2 pixels under the baseline)
#   above   Hebrew rafe, centred over the letter (drawn for an 11-pixel letter, one pixel clear of it)
#   holam   over the letter's left corner; shin / sin: the dots over shin's right and left arms
#   inside  dagesh, mappiq, shuruk: a dot in the letter's hollow
#   top     Latin and Cyrillic accents, drawn over a lowercase letter, rising with the letter's top
#   bottom  cedilla, under the letter
MARKS = ("below", "above", "holam", "shin", "sin", "inside", "top", "bottom")
# Anchors placed by hand: (glyph, class): (x, y) in pixels, where the mark's column 0 and row 0 go.
ANCHORS_BY_SIZE = {"regular": {
    ("qof", "below"): (4, 0),          # under the bowl, clear of the leg
    ("finalkaf", "below"): (3, 7),     # final kaf carries its points inside, as in print
    ("finalnun", "below"): (0, 0),
    ("vav", "inside"): (0, 5),         # shuruk: beside the stem
    ("zayin", "inside"): (0, 5),
    ("nun", "inside"): (0, 5),
    ("yod", "inside"): (0, 8),
    ("finalnun", "inside"): (0, 5),
    ("gimel", "inside"): (0, 6),
    ("yod_yod", "inside"): (4, 8),
    ("vav_vav", "inside"): (0, 5),
    ("vav_yod", "inside"): (0, 5),
}, "mini": {
    ("qof", "below"): (3, 0),
    ("finalkaf", "below"): (2, 4),
    ("finalnun", "below"): (0, 0),
    ("vav", "inside"): (0, 3),
    ("zayin", "inside"): (0, 3),
    ("nun", "inside"): (0, 3),
    ("yod", "inside"): (0, 5),
    ("finalnun", "inside"): (0, 3),
    ("gimel", "inside"): (0, 3),
    ("yod_yod", "inside"): (3, 5),
    ("vav_vav", "inside"): (0, 3),
    ("vav_yod", "inside"): (0, 3),
}}
ANCHORS = ANCHORS_BY_SIZE["regular"]


def hebrew_anchors(name, px, cls, mark_px):
    if (name, cls) in ANCHORS:
        return ANCHORS[(name, cls)]
    above = [(x, y) for x, y in px if y >= 0]
    bx0 = min(x for x, y in above); bx1 = max(x for x, y in above)
    cx = (bx0 + bx1 + 1) // 2
    if cls == "below":
        return cx, 0
    if cls == "inside":
        # a pixel with nothing round it; in the Mini's small letters, one with nothing beside, above or below it
        tries = [(-1, 0, 1)] + ([(0,)] if MINI else [])
        for near in tries:
            best = None
            for y in range(1, HEBREW_TOP):
                for x in range(bx0 + 1, bx1):
                    if any((x + i, y + j) in px for i in near for j in near):
                        continue
                    if len(near) == 1 and any(q in px for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))):
                        continue
                    left = any((i, y) in px for i in range(bx0, x)); right = any((i, y) in px for i in range(x + 1, bx1 + 1))
                    up = any((x, j) in px for j in range(y + 1, 21)); down = any((x, j) in px for j in range(-4, y))
                    if not ((left and right) or (up and (left or right or down))):
                        continue
                    d = abs(2 * x - bx0 - bx1) + abs(y - HEBREW_TOP // 2) * 2
                    if best is None or d < best[0]:
                        best = (d, x, y)
            if best is not None:
                break
        if best is None and BOLD:     # the bold's wider strokes can fill the hollow: the middle, then
            return cx, HEBREW_TOP // 2
        if best is None:
            sys.exit(f"{name}: nowhere to put a dagesh; add it to ANCHORS")
        return best[1], best[2]
    x = {"above": cx, "holam": bx0, "sin": bx0, "shin": bx1}[cls]
    # rise over whatever ink is under the mark
    mx0 = min(a for a, b in mark_px); mx1 = max(a for a, b in mark_px)
    under = [y for a, y in px if x + mx0 - 1 <= a <= x + mx1 + 1]
    return x, max(max(under, default=HEBREW_TOP), HEBREW_TOP) - HEBREW_TOP


def latin_anchor(px, cls, mark_px):
    bx0 = min(x for x, y in px); bx1 = max(x for x, y in px)
    x = (bx0 + bx1 + 1) // 2
    return (x, 0) if cls == "bottom" else (x, max(y for x, y in px) - XTOP)


def is_hebrew(cps):
    return any(0x05D0 <= c <= 0x05F2 or 0xFB1D <= c <= 0xFB4F for c in cps)


def features(glyphs, order, cache, italic=False, extra=""):
    """The OpenType feature code: the hand-written sources/features.fea, and the generated parts.
    In the italic, the anchors move right with the rows they're on, as the letters do."""
    hand = usable((ROOT / "sources" / "features.fea").read_text(encoding="utf-8"), set(glyphs))
    # languagesystems first, then the generated ccmp and ss01 (so ss01's marks are in place before the coding
    # ligatures look for theirs), then the hand-written features
    head = "".join(l + "\n" for l in hand.splitlines() if l.startswith("languagesystem"))
    hand = "\n".join(l for l in hand.splitlines() if not l.startswith("languagesystem")) + "\n"
    fea = [head]
    olds = [n for n in order if n.endswith(".2022") and n[:-5] in glyphs]
    if "dotlessi" in glyphs:
        fea.append("feature ccmp {\n    # Wendy's 2022 drawing of a mark: the character, a zero-width joiner and !\n"
                   + "".join(f"    sub {n[:-5]} zwj exclam by {n};\n" for n in olds)
                   + "    sub i' @TOPMARKS by dotlessi;\n} ccmp;\n")
    if olds:
        fea.append('feature ss01 {\n    featureNames { name "Wendy\'s 2022 punctuation"; };\n'
                   + "".join(f"    sub {n[:-5]} by {n};\n" for n in olds) + "} ss01;\n")
    fea.append(hand)
    fea.append(extra)
    marks = {c: [n for n in order if glyphs[n]["cls"] == c] for c in MARKS}
    lines = ["feature mark {"]
    for cls, names in marks.items():
        if not names:
            continue
        for n in names:
            lines.append(f"    markClass {n} <anchor 0 0> @M_{cls};")
    for cls, names in marks.items():
        if not names:
            continue
        mark_px = set().union(*(cache[n][0] for n in names))
        hebrew = cls not in ("top", "bottom")
        lines.append(f"    lookup {cls} {{")
        for n in order:
            g = glyphs[n]
            if g["cls"] or not g["cps"] or not cache[n][0]:
                continue
            letter = all(unicodedata.category(chr(c)).startswith("L") for c in g["cps"])
            if not letter or is_hebrew(g["cps"]) != hebrew:
                continue
            if 0xE000 <= g["cps"][0] <= 0xF8FF:    # Graflect takes no accents
                continue
            px = cache[n][0]
            x, y = hebrew_anchors(n, px, cls, mark_px) if hebrew else latin_anchor(px, cls, mark_px)
            if italic:
                r0 = min(b for a, b in mark_px)
                x += shift(y + r0) - shift(r0)
            lines.append(f"        pos base {n} <anchor {x * PX} {y * PX}> mark @M_{cls};")
        lines.append(f"    }} {cls};")
    lines.append("} mark;")
    fea.append("\n".join(lines) + "\n")
    # GDEF: what's a mark, what's a ligature
    ligs = sorted(set(re.findall(r"sub (?:[\w.]+ ){2,}by ([\w.]+);", hand)))
    allmarks = [n for n in order if glyphs[n]["cls"]]
    bases = [n for n in order if n not in ligs and n not in allmarks and n != ".notdef"]
    fea.insert(1, f"@TOPMARKS = [{' '.join(marks['top'])}];\n")
    fea.append(f"table GDEF {{\n    GlyphClassDef [{' '.join(bases)}], [{' '.join(ligs)}], [{' '.join(allmarks)}], ;\n}} GDEF;\n")
    return "\n".join(fea)


# ---- the styles. Bold and italic are rules applied to the grids (see the top of this file).
def embolden(px, adv, mark=False):
    """Each stroke one pixel wider, to its right; where that would close a one-pixel gap (between the
    stems of m, the strokes of “ or Ж), to its left instead, or not at all."""
    out = set(px)
    for x, y in px:
        if (x + 1, y) in px:
            continue
        if (x + 2, y) not in px:
            out.add((x + 1, y))
        elif (x - 1, y) not in px and (x - 2, y) not in px:
            out.add((x - 1, y))
    if min((x for x, y in out), default=0) < 0 and not mark:
        out = {(x + 1, y) for x, y in out}
    return out, (adv if mark else adv + 1)


def shift(y):
    """italic: how far right the row y (0 = on the baseline) moves"""
    return y // SLOPE if y >= 0 else -((-y - 1) // SLOPE + 1)


def slant(px):
    return {(x + shift(y), y) for x, y in px}


def tabular(glyphs, order, cache):
    """digit.tnum: each digit centred in the widest digit's advance (font-variant-numeric: tabular-nums)."""
    digits = [n for n in DIGITS if n in cache]
    if not digits:
        return ""
    width = max(cache[n][1] for n in digits)
    for n in digits:
        px, adv = cache[n]
        x0 = min(x for x, y in px); x1 = max(x for x, y in px)
        dx = (width - (x1 - x0 + 1)) // 2 - x0
        name = n + ".tnum"
        cache[name] = ({(x + dx, y) for x, y in px}, width)
        glyphs[name] = {"name": name, "cps": [], "cls": None, "rows": [], "recipe": "", "where": "tnum"}
        order.append(name)
    return "feature tnum {\n" + "".join(f"    sub {n} by {n}.tnum;\n" for n in digits) + "} tnum;\n"


DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def configure(size):
    global PX, ASCENT, DESCENT, WIN_ASCENT, WIN_DESCENT, XTOP, HEBREW_TOP, ANCHORS
    c = SIZES[size]
    PX, ASCENT, DESCENT, WIN_ASCENT, WIN_DESCENT = c["PX"], c["ASCENT"], c["DESCENT"], c["WIN_ASCENT"], c["WIN_DESCENT"]
    XTOP, HEBREW_TOP = c["XTOP"], c["HEBREW_TOP"]
    ANCHORS = ANCHORS_BY_SIZE[size]


MINI_LEAVES_OUT = ("50-graflect", "61-greek", "63-capitals")   # not drawn small (yet)


def sources(size, bold):
    """-> glyphs, order. The Mini: sources-mini/ drawn over the recipes of sources/ (a drawn glyph that the Mini
    doesn't draw again is left out, and so is every glyph made from one)."""
    main_dir = ROOT / "sources"
    if size == "regular":
        glyphs, order = load(sorted(main_dir.glob("*.txt")))
    else:
        base, border = load(sorted(main_dir.glob("*.txt")))
        mini, morder = load(sorted((ROOT / "sources-mini").glob("*.txt")))
        glyphs, order = {}, []
        for n in border:
            g = base[n]
            if g["where"].startswith(MINI_LEAVES_OUT):
                continue
            if n in mini:
                glyphs[n] = mini[n]
            elif g["recipe"] or not g["rows"]:
                glyphs[n] = g
            elif not any("#" in r for r in g["rows"]):     # a space: two thirds as wide
                w = round((len(g["rows"][0]) - 1) * 2 / 3)
                glyphs[n] = dict(g, rows=["_" + "." * w])
            else:
                continue
            order.append(n)
        for n in morder:
            if n not in glyphs:
                glyphs[n] = mini[n]; order.append(n)
        # drop what's made of something the Mini doesn't have
        changed = True
        while changed:
            changed = False
            for n in list(order):
                parts = [t.strip().partition("@")[0] for t in glyphs[n]["recipe"].split("+")] if glyphs[n]["recipe"] else []
                if any(p not in glyphs for p in parts):
                    del glyphs[n]; order.remove(n); changed = True
        # and a letter whose other case the Mini doesn't have
        have = {c for n in order for c in glyphs[n]["cps"]}
        for n in list(order):
            cps = glyphs[n]["cps"]
            if len(cps) == 1 and chr(cps[0]).isalpha():
                other = chr(cps[0]).swapcase()
                if len(other) == 1 and other != chr(cps[0]) and ord(other) not in have and not (0x1E00 <= ord(other) <= 0x1EFF):
                    del glyphs[n]; order.remove(n)
        main_dir = ROOT / "sources-mini"
    if bold:
        drawn, _ = load(sorted((main_dir / "bold").glob("*.txt")))
        for n, g in drawn.items():
            if n not in glyphs:
                sys.exit(f"{g['where']}: {n} is drawn in bold but not in the regular")
            g["cps"], g["cls"], g["bold"] = glyphs[n]["cps"], glyphs[n]["cls"], True
            glyphs[n] = g
    return glyphs, order


def usable(fea, names):
    """Leave out the rules of the hand-written features that name a glyph this font doesn't have."""
    out = []
    for line in fea.splitlines():
        m = re.match(r"\s*sub (.+?) by ([\w.]+);", line)
        if m and any(t not in names for t in m.group(1).replace("'", "").split() + [m.group(2)] if not t.startswith("@")):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


STYLES = [  # (file name, family, subfamily, weight, bold, italic)
    ("Regular", "Regular", 400, False, False),
    ("Bold", "Bold", 700, True, False),
    ("Italic", "Italic", 400, False, True),
    ("BoldItalic", "Bold Italic", 700, True, True),
]


def build(size, style):
    tag, sub, weight, bold, italic = style
    configure(size)
    global BOLD, MINI
    BOLD, MINI = bold, size == "mini"
    family = FAMILIES[size]
    ps = family.replace(" ", "")
    glyphs, order = sources(size, bold)
    cache = {}
    order = [".notdef", "space"] + [n for n in order if n not in (".notdef", "space")]
    # bold: every drawn grid (not the ones drawn bold already) one pixel wider, before the accented letters are put together
    if bold:
        for n in order:
            g = glyphs[n]
            if not g["recipe"] and not g.get("bold") and g["rows"] and n != ".notdef":
                cache[n] = embolden(*bitmap(g), mark=bool(g["cls"]))
    for name in order:
        resolve(glyphs, name, cache)
    for name in order:
        if glyphs[name]["cls"]:
            px = cache[name][0]
            mx = min(x for x, y in px) + max(x for x, y in px)
            cache[name] = ({(x - mx // 2, y) for x, y in px}, 0)
    extra = tabular(glyphs, order, cache)
    cmap, glyf, hmtx = {}, {}, {}
    for name in order:
        px, adv = cache[name]
        if italic:
            px = slant(px)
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
        if ys and (max(ys) + 1 > WIN_ASCENT or min(ys) < -WIN_DESCENT):
            sys.exit(f"{family}: {name} reaches past the line ({min(ys)}..{max(ys) + 1}); it is -{WIN_DESCENT}..{WIN_ASCENT}")

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(hmtx)
    fb.setupHorizontalHeader(ascent=ASCENT * PX, descent=-DESCENT * PX, lineGap=0)
    names = dict(NAMES)
    names.update({1: family, 2: sub, 3: f"{VERSION};NONE;{ps}-{tag}", 4: f"{family} {sub}".replace(" Regular", ""),
                  6: f"{ps}-{tag}"})
    if size == "mini":
        names[10] = "Selyodka drawn again for small text, 16 pixels to the em."
    if names[4] == family:
        names[4] = f"{family} Regular"
    fb.setupNameTable({k: v for k, v in names.items() if k != 0} | {"copyright": names[0]}, mac=False)
    xh = max(y for x, y in cache["x"][0]) + 1 if "x" in cache else 0
    cap = max(y for x, y in cache["H"][0]) + 1 if "H" in cache else 0
    fs = (0x20 if bold else 0) | (0x01 if italic else 0) | (0x40 if not bold and not italic else 0) | 0x80
    fb.setupOS2(
        version=4, achVendID="NONE", usWeightClass=weight, usWidthClass=5, fsType=0,
        fsSelection=fs,  # USE_TYPO_METRICS
        sTypoAscender=ASCENT * PX, sTypoDescender=-DESCENT * PX, sTypoLineGap=0,
        usWinAscent=WIN_ASCENT * PX, usWinDescent=WIN_DESCENT * PX,
        sxHeight=xh * PX, sCapHeight=cap * PX,
        ySubscriptXSize=600, ySubscriptYSize=600, ySubscriptYOffset=150,
        ySuperscriptXSize=600, ySuperscriptYSize=600, ySuperscriptYOffset=400,
        yStrikeoutSize=PX, yStrikeoutPosition=(4 if PX == 50 else 3) * PX,
    )
    fb.setupPost(underlinePosition=-2 * PX, underlineThickness=PX,
                 italicAngle=-math.degrees(math.atan(1 / SLOPE)) if italic else 0)
    font = fb.font
    font["head"].macStyle = (1 if bold else 0) | (2 if italic else 0)
    if italic:
        font["hhea"].caretSlopeRise, font["hhea"].caretSlopeRun = SLOPE, 1
    from fontTools.otlLib.builder import buildStatTable
    # STAT: where this one font sits on the family's two axes
    w = dict(value=weight, name="Bold") if bold else dict(value=400, name="Regular", flags=0x2, linkedValue=700)
    it = dict(value=1, name="Italic") if italic else dict(value=0, name="Roman", flags=0x2, linkedValue=1)
    buildStatTable(font, [dict(tag="wght", name="Weight", values=[w]), dict(tag="ital", name="Italic", values=[it])],
                   macNames=False)
    fea = features(glyphs, order, cache, italic, extra)
    if "--fea" in sys.argv:
        (ROOT / "build" / f"features.{ps}-{tag}.fea").write_text(fea, encoding="utf-8")
    addOpenTypeFeaturesFromString(font, fea)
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
    font["OS/2"].recalcUnicodeRanges(font)
    font["OS/2"].recalcCodePageRanges(font)
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    file = ps if tag == "Regular" else f"{ps}-{tag}"
    font.recalcTimestamp = False
    font.save(out / f"{file}.ttf")
    font = TTFont(out / f"{file}.ttf", recalcTimestamp=False)
    font.flavor = "woff2"
    font.save(out / f"{file}.woff2")
    print(f"{family} {sub}: {len(order)} glyphs, {len(cmap)} characters -> dist/{file}.ttf, .woff2")


def main():
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for size in SIZES:
        if size == "mini" and not (ROOT / "sources-mini").is_dir():
            continue
        for style in STYLES:
            if only and f"{size}-{style[0]}".lower() not in [o.lower() for o in only] and size not in only:
                continue
            build(size, style)
    out = ROOT / "dist"
    (out / "Selyodka-LICENSE.txt").write_text((ROOT / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    main()
