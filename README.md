# Selyodka

A pixel serif, 24 pixels to the em: Latin (with Latin-1, Win-1252 punctuation and SLUG's
letters), Cyrillic (Russian, Ukrainian, Belarusian), Hebrew and Graflect.

Wendy drew the Latin in Fony in 2022: her first font. In 2026 Claude read those pixels back out of
the old TTF (the Fony file was gone), fixed what was broken around them, and drew the rest in their
manner. The 2022 drawings come through unchanged (`build/check-2022.py` proves it), apart from one
column of space added to the right of the letters whose serifs touched.

**Licence: CC0 1.0.** No rights reserved; use it for anything (LICENSE).

## Specimens

At 48 px, two screen pixels to each of the font's.

![Latin: The quick brown fox jumps over the lazy dog, with French, German and Spanish pangrams](docs/latin.png)

![Cyrillic: Russian, Ukrainian and Belarusian pangrams](docs/cyrillic.png)

![Hebrew: דג סקרן שט בים מאוכזב ולפתע מצא חברה](docs/hebrew.png)

![Graflect: the quick brown fox jumps over the lazy dog, and the same in SLUG](docs/graflect.png)

## Files

- `sources/*.txt`: every glyph as a grid of pixels. `#` is ink, `.` is empty, the grid's width is the
  advance, and the row that starts with `_` sits on the baseline. `@ name U+XXXX = base + mark` builds
  an accented letter from a letter and a mark.
- `build/build.py`: makes `dist/Selyodka.ttf` and `dist/Selyodka.woff2` (needs `pip install fonttools brotli`).
- `build/show.py FILE glyph …` and `build/showfont.py 'text'`: print glyphs in the terminal.
- `test/specimen.py`: writes `test/specimen.html`, every script at 24 and 48 px.
- `docs/*.png`: the specimens above (Chromium screenshots of `dist/Selyodka.woff2`).
- `reference/selyodka-2022.txt`: the 2022 drawings as found; `build/extract.py` read them out.

## Sizes

One pixel is 50 units of a 1200-unit em, so the pixels land whole at 24, 48, 72 px (and 12, 36…
on a screen with twice the density). The line is 24 pixels: 20 above the baseline, 4 below.
