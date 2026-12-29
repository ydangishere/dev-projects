// Exports every showcase page into one PDF, one tall page each. Needs the dev server.
import { mkdirSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
import { PDFDocument } from 'pdf-lib';

const base = process.argv[2] ?? 'http://127.0.0.1:5180';
const names = ['brand', 'foundations', 'components', 'ai-review', 'states'];
const browser = await chromium.launch({ channel: 'chrome' });
const parts = await Promise.all(names.map(async (n) => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  await page.emulateMedia({ media: 'screen' });
  await page.goto(`${base}/${n}`);
  await page.locator('h1').waitFor();
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(600);
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  return page.pdf({ width: '1440px', height: `${height + 2}px`, printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
}));
await browser.close();
const doc = await PDFDocument.create();
doc.setTitle('Care Concept design system');
for (const p of parts) {
  const src = await PDFDocument.load(p);
  console.log('pages', src.getPageCount());
  for (const c of await doc.copyPages(src, src.getPageIndices())) doc.addPage(c);
}
mkdirSync('artifacts', { recursive: true });
writeFileSync('artifacts/care-concept-design-system.pdf', await doc.save());
