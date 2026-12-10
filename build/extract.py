"""One-off: read Selyodka 2022's pixels back out of its TTF into sources/selyodka-2022.txt.
Every corner of the 2022 outlines sits on a grid of 1000/24 units, with the baseline 450 units low,
so sampling each pixel's centre recovers the drawing exactly."""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.pointInsidePen import PointInsidePen
src, out = sys.argv[1], sys.argv[2]
f = TTFont(src); gs = f.getGlyphSet(); g = f['glyf']; hm = f['hmtx']
P = 1000 / 24; BASE = -450
cmap = f.getBestCmap(); rev = {}
for c, n in cmap.items(): rev.setdefault(n, []).append(c)
TOP, BOT = 22, -8  # rows sampled: from 16 px above the baseline to 6 below
lines = []
for n in f.getGlyphOrder():
    if g[n].numberOfContours <= 0 or n == '.notdef': continue
    w = round(hm[n][0] / P)
    rows = []
    for yi in range(TOP - 1, BOT - 1, -1):
        y = BASE + (yi + 0.5) * P; r = ''
        for xi in range(w):
            p = PointInsidePen(gs, ((xi + 0.5) * P, y)); gs[n].draw(p)
            r += '#' if p.getResult() else '.'
        rows.append((yi, r))
    while rows and '#' not in rows[0][1] and rows[0][0] > 0: rows.pop(0)
    while rows and '#' not in rows[-1][1] and rows[-1][0] < 0: rows.pop()
    us = ' '.join('U+%04X' % c for c in sorted(rev.get(n, [])))
    lines.append(f'@ {n} {us}')
    for yi, r in rows:
        lines.append(('_' if yi == 0 else ' ') + r)
    lines.append('')
open(out, 'w').write('\n'.join(lines))
