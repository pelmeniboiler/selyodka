// Screenshots of test/features.html into docs/ (node test/features.js; needs Playwright's Chromium).
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
  const p = await b.newPage({ viewport: { width: 880, height: 600 } });
  await p.goto('file://' + path.resolve(__dirname, 'features.html'));
  await p.evaluate(() => document.fonts.ready);
  for (const id of ['punctuation', '2022', 'nikud', 'ligatures', 'code']) {
    const el = await p.$('[id="' + id + '"]');
    await el.screenshot({ path: path.resolve(__dirname, '../docs', (id === '2022' ? 'punctuation-2022' : id) + '.png') });
  }
  await b.close();
})();
