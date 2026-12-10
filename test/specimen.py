"""Write test/specimen.html: Selyodka at its sizes in every script it draws. Open it in a browser."""
import html, sys
from pathlib import Path
T = Path(__file__).resolve().parent
SAMPLES = [
    ("Latin", "The quick brown fox jumps over the lazy dog. 0123456789"),
    ("Latin-1", "Größe, café, naïve, façade, Ærø, Œuvre — “quotes” ‘and’ «guillemets» … 5 € £ ¥ © ® ™ §"),
    ("SLUG", "wxns yü bīkxm fxmilyr with græflekt, yü wil faind it pásibl tü hīr mai æksent; šō ž õ ö"),
    ("Russian", "Съешь же ещё этих мягких французских булок, да выпей чаю. Селёдка под шубой №1"),
    ("Ukrainian", "Ґанок, їжак, єнот, Київ"),
    ("Hebrew", "דג סקרן שט בים מאוכזב ולפתע מצא חברה"),
    ("Graflect", sys.argv[1] if len(sys.argv) > 1 else ""),
]
rows = []
for label, text in SAMPLES:
    d = ' dir="rtl"' if label == "Hebrew" else ""
    rows.append(f'<div class=l>{label}</div>')
    for size in (24, 48):
        rows.append(f'<p{d} style="font-size:{size}px">{html.escape(text)}</p>')
page = f"""<!doctype html><meta charset=utf-8><title>Selyodka specimen</title><style>
@font-face{{font-family:Sel;src:url(../dist/Selyodka.woff2)}}
body{{margin:16px;background:#fff;color:#000;font-family:Sel;width:1500px}}
p{{margin:0;line-height:normal}} .l{{font:12px sans-serif;color:#666;margin-top:10px}}
</style>{''.join(rows)}"""
(T / "specimen.html").write_text(page, encoding="utf-8")
