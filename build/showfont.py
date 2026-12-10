"""Print characters as the built font draws them: python3 build/showfont.py 'ÀÄé'"""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.pointInsidePen import PointInsidePen
f = TTFont(sys.argv[2] if len(sys.argv) > 2 else 'dist/Selyodka.ttf'); gs = f.getGlyphSet(); cm = f.getBestCmap()
P = 50
text = sys.argv[1]
cols = []
for ch in text:
    n = cm.get(ord(ch))
    if not n: cols.append(['?'] * 24); continue
    w = f['hmtx'][n][0] // P; col = []
    for y in range(19, -5, -1):
        r = ''
        for x in range(w):
            p = PointInsidePen(gs, ((x + .5) * P, (y + .5) * P)); gs[n].draw(p); r += '█' if p.getResult() else ' '
        col.append(r)
    cols.append(col)
rows = [''.join(c[i] for c in cols) for i in range(24)]
while rows and not rows[0].strip(): rows.pop(0)
while rows and not rows[-1].strip(): rows.pop()
print('\n'.join(rows))
