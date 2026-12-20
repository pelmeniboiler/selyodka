// Every character Selyodka maps (its cmap), sorted into the README's four pictures (test/features.js puts them
// under the pangrams in test/pangrams.html), so a new character shows up there by itself.
const fs = require('fs');

function cmap(file) {
  const b = fs.readFileSync(file);
  const tables = b.readUInt16BE(4);
  let off = 0;
  for (let i = 0; i < tables; i++) if (b.toString('latin1', 12 + 16 * i, 16 + 16 * i) === 'cmap') off = b.readUInt32BE(20 + 16 * i);
  const codes = new Set();
  for (let i = 0, n = b.readUInt16BE(off + 2); i < n; i++) {
    const t = off + b.readUInt32BE(off + 8 + 8 * i);
    if (b.readUInt16BE(t) !== 4) continue;
    const segs = b.readUInt16BE(t + 6) / 2, ends = t + 14, starts = ends + 2 * segs + 2;
    for (let s = 0; s < segs; s++) {
      const end = b.readUInt16BE(ends + 2 * s), start = b.readUInt16BE(starts + 2 * s);
      for (let c = start; c <= end && c !== 0xffff; c++) codes.add(c);
    }
  }
  return [...codes].sort((a, z) => a - z);
}

const invisible = (c) => /[\p{Z}\p{Cc}\p{Cf}]/u.test(String.fromCodePoint(c)) || c === 0x20;
const mark = (c) => /\p{M}/u.test(String.fromCodePoint(c));
const letter = (c) => /\p{L}/u.test(String.fromCodePoint(c));
const number = (c) => /\p{N}/u.test(String.fromCodePoint(c));
const ipa = (c) => (c >= 0x250 && c <= 0x2ff) || (c >= 0x1d00 && c <= 0x1dbf);
const greek = (c) => c >= 0x370 && c <= 0x3ff;
const cyrillic = (c) => c >= 0x400 && c <= 0x52f;
const hebrew = (c) => (c >= 0x590 && c <= 0x5ff) || (c >= 0xfb1d && c <= 0xfb4f);
const graflect = (c) => c === 0xec71 || (c >= 0xecbf && c <= 0xeced);
const other = (c) => !greek(c) && !cyrillic(c) && !hebrew(c) && !graflect(c);

function inventory(file) {
  const all = cmap(file).filter((c) => !invisible(c));
  const s = (f, carrier) => all.filter(f).map((c) => (carrier ? carrier(c) : '') + String.fromCodePoint(c)).join(carrier ? ' ' : '');
  return {
    latin: [
      ['Latin', s((c) => other(c) && letter(c) && !ipa(c))],
      ['IPA', s((c) => other(c) && ipa(c) && !mark(c))],
      ['Accents', s((c) => other(c) && mark(c), () => 'o')],
      ['Greek', s((c) => greek(c))],
      ['Numbers', s((c) => other(c) && number(c))],
      ['Punctuation and signs', s((c) => other(c) && !ipa(c) && !letter(c) && !number(c) && !mark(c))],
    ],
    cyrillic: [['Cyrillic', s(cyrillic)]],
    hebrew: [
      ['Letters and signs', s((c) => hebrew(c) && !mark(c))],
      ['Nikud', s((c) => hebrew(c) && mark(c), (c) => (c === 0x5c1 || c === 0x5c2 ? 'ש' : 'ב'))],
    ],
    graflect: [['Letters', s(graflect)]],
  };
}

module.exports = { inventory };
if (require.main === module) console.log(JSON.stringify(inventory(process.argv[2] || 'dist/Selyodka.ttf'), null, 1));
