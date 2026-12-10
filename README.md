# Selyodka

A pixel serif, 24 pixels to the em: Latin, Cyrillic, Hebrew and Graflect.


**Licence: CC0 1.0.** No rights reserved; use it for anything (LICENSE).

## Files

- `sources/*.txt`: every glyph as a grid of pixels. `#` is ink, `.` is empty, the grid's width is the
  advance, and the row that starts with `_` sits on the baseline. `@ name U+XXXX = base + mark` builds
  an accented letter from a letter and a mark.
- `build/build.py`: makes `dist/Selyodka.ttf` and `dist/Selyodka.woff2` (needs `pip install fonttools brotli`).
- `build/show.py FILE glyph …` and `build/showfont.py 'text'`: print glyphs in the terminal.
- `test/specimen.py`: writes `test/specimen.html`, every script at 24 and 48 px.
- `reference/selyodka-2022.txt`: the 2022 drawings as found; `build/extract.py` read them out.

## Sizes

One pixel is 50 units of a 1200-unit em, so the pixels land whole at 24, 48, 72 px (and 12, 36…
on a screen with twice the density). The line is 24 pixels: 20 above the baseline, 4 below.
