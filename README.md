# Selyodka

A pixel serif, 24 pixels to the em: Latin, Cyrillic, Hebrew and Graflect.


**Licence: CC0 1.0.** No rights reserved; use it for anything (LICENSE).

## Specimens

![Latin: The quick brown fox jumps over the lazy dog, with French, German and Spanish pangrams](docs/latin.png)

![Cyrillic: Russian, Ukrainian and Belarusian pangrams](docs/cyrillic.png)

![Hebrew: דג סקרן שט בים מאוכזב ולפתע מצא חברה](docs/hebrew.png)

![Graflect: the quick brown fox jumps over the lazy dog, and the same in SLUG](docs/graflect.png)

## Features (2.100)

![Punctuation: “Well!” she said; ‘quietly…’ (50% & 2/3) [a] {b} #1 @home‽](docs/punctuation.png)

![Wendy's 2022 punctuation, each typed as the mark, a zero-width joiner and !](docs/punctuation-2022.png)

![Hebrew points: מַה נִּשְׁתַּנָּה הַלַּיְלָה הַזֶּה, חֲלוֹם עֳנִי קֻמְקוּם שׂוּם אֱמֶת](docs/nikud.png)

![Ligatures: office fluffy waffle first act; אלה װ ױ ײ אאא; the ShZh](docs/ligatures.png)

![Coding ligatures: -> <- <-> => <= >= != == === |> :: // ++ -->](docs/code.png)

- **Punctuation** sits where readers expect it: marks on the baseline, dots the size of i's, maths on the axis.
- **Wendy's 2022 punctuation** is all still there. Type a mark, a zero-width joiner (U+200D) and `!`
  to get her drawing of it (`[` `‍` `!` is her patterned bracket), or turn on `ss01` for all of them
  (`font-feature-settings: "ss01"`). Her drawings are the `*.2022` glyphs in `sources/10-latin.txt`.
- **Hebrew points**: every vowel point, dagesh, shin and sin dots, holam, rafe, meteg and qamats qatan,
  placed on each letter by the `mark` feature.
- **Combining accents** (U+0300…) go on any Latin or Cyrillic letter.
- **Ligatures**: fi fl ff ffi ffl (`liga`, on by default); st, ct, a curly q and y (also `swsh` alone), and in Hebrew alef-lamed, װ ױ ײ from
  their two letters and alef-alef-alef (`dlig`: `font-variant-ligatures: discretionary-ligatures`).
- **The ShZh**, Wendy's mark: Ш, a zero-width joiner and Ж (`rlig`, always on).
- **Coding ligatures** (`calt`, on by default; `font-feature-settings: "calt" 0` turns them off):
  `->` `<-` `<->` `=>` `<=>` `<=` `>=` `!=` `==` `===` `!==` `-->` `<--` `<<` `>>` `::` `||` `//` `++` `|>` `<|`.
  Most are the arrows and maths they stand for (→ ⇒ ≤ ≠ ≡ …), which the font also has as characters.

## Files

- `sources/*.txt`: every glyph as a grid of pixels. `#` is ink, `.` is empty, the grid's width is the
  advance, and the row that starts with `_` sits on the baseline. `@ name U+XXXX = base + mark` builds
  an accented letter from a letter and a mark.
- `sources/features.fea`: the ligatures. `build/build.py` adds the rest of the OpenType features: the 2022
  punctuation (`ccmp`, `ss01`) and the marks' places (`mark`, worked out from the pixels; `ANCHORS` moves one).
- `build/build.py`: makes `dist/Selyodka.ttf` and `dist/Selyodka.woff2` (needs `pip install fonttools brotli`).
- `build/show.py FILE glyph …` and `build/showfont.py 'text'`: print glyphs in the terminal.
- `test/specimen.py`: writes `test/specimen.html`, every script at 24 and 48 px.
- `docs/*.png`: the specimens above (Chromium screenshots of `dist/Selyodka.woff2`; the features ones are
  `test/features.html`, taken by `node test/features.js`).
- `reference/selyodka-2022.txt`: the 2022 drawings as found; `build/extract.py` read them out.

## Sizes

One pixel is 50 units of a 1200-unit em, so the pixels land whole at 24, 48, 72 px (and 12, 36…
on a screen with twice the density). The line is 24 pixels: 20 above the baseline, 4 below.
