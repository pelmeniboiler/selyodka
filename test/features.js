// Screenshots of test/features.html and test/pangrams.html into docs/ (node test/features.js; needs Playwright's Chromium).
const { chromium } = require('playwright');
const path = require('path');
const { inventory } = require('./inventory');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
  const p = await b.newPage({ viewport: { width: 880, height: 600 } });
  await p.goto('file://' + path.resolve(__dirname, 'features.html'));
  await p.evaluate(() => document.fonts.ready);
  for (const id of ['punctuation', '2022', 'nikud', 'ligatures', 'code']) {
    const el = await p.$('[id="' + id + '"]');
    await el.screenshot({ path: path.resolve(__dirname, '../docs', (id === '2022' ? 'punctuation-2022' : id) + '.png') });
  }
  // The README's pangrams (test/pangrams.html) and full inventory, each language as it is written: the Hebrew right to left.
  await p.goto('file://' + path.resolve(__dirname, 'pangrams.html'));
  // Then everything else the font has, in the picture of its script.
  await p.evaluate((inv) => {
    for (const [id, rows] of Object.entries(inv)) for (const [label, text] of rows) {
      const sec = document.getElementById(id), l = document.createElement('div'), t = document.createElement('p');
      l.className = 'l'; l.textContent = label; t.className = 'inv' + (id === 'hebrew' ? ' rtl' : ''); t.textContent = text;
      sec.append(l, t);
    }
  }, inventory(path.resolve(__dirname, '../dist/Selyodka.ttf')));
  await p.evaluate(() => document.fonts.ready);
  for (const id of ['latin', 'cyrillic', 'hebrew', 'graflect']) {
    await (await p.$('#' + id)).screenshot({ path: path.resolve(__dirname, '../docs', id + '.png') });
  }
  await b.close();
})();
