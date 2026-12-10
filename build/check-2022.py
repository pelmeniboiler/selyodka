"""Check that the 2022 drawings come through unchanged: sample every pixel (at quarter-pixel
points, so a misplaced edge shows) in the 2022 font and in dist/Selyodka.ttf and compare."""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.pointInsidePen import PointInsidePen
old = TTFont(sys.argv[1]); new = TTFont(sys.argv[2])
P0, B0 = 1000 / 24, -450; P1 = 50
og, ng = old.getGlyphSet(), new.getGlyphSet()
ocm, ncm = old.getBestCmap(), new.getBestCmap()
bad = 0; n = 0
for cp, on in ocm.items():
    if old['glyf'][on].numberOfContours <= 0 or cp not in ncm: continue
    nn = ncm[cp]; n += 1
    ox = new['hmtx'][nn][0] // P1  # columns in the new glyph
    for yi in range(-6 * 4, 18 * 4):
        for xi in range(0, 12 * 4):
            fx, fy = (xi + 0.5) / 4, (yi + 0.5) / 4
            a = PointInsidePen(og, (fx * P0, B0 + fy * P0)); og[on].draw(a)
            b = PointInsidePen(ng, (fx * P1, fy * P1)); ng[nn].draw(b)
            if a.getResult() != b.getResult():
                bad += 1; print('differs', chr(cp), fx, fy); break
print(n, 'glyphs compared,', bad, 'differences')
