// Browser check against a running server: axe, overflow, console errors, key interactions, screenshots.
import { mkdirSync, readFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const base = process.argv[2] ?? 'http://127.0.0.1:5180';
const out = 'artifacts/screenshots';
mkdirSync(out, { recursive: true });
const axe = readFileSync('node_modules/axe-core/axe.min.js', 'utf8');
const pages = ['brand', 'foundations', 'components', 'ai-review', 'states'];
const sizes = { desktop: [1440, 900], tablet: [820, 1180] };
let failed = 0;
const report = (ok, msg) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); };
const browser = await chromium.launch({ channel: 'chrome' });

const scan = async (page, name) => {
  await page.evaluate(axe);
  const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] })).violations.map((x) => `${x.id}: ${x.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' ; ')}`));
  report(v.length === 0, `${name} axe WCAG A/AA${v.length ? '\n     ' + v.join('\n     ') : ''}`);
};

await Promise.all(Object.entries(sizes).map(async ([size, [width, height]]) => {
  const ctx = await browser.newContext({ viewport: { width, height }, hasTouch: size === 'tablet', reducedMotion: 'reduce' });
  await Promise.all(pages.map(async (p) => {
    const page = await ctx.newPage();
    const errors = [];
    page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.goto(`${base}/${p}`, { waitUntil: 'load' });
    await page.locator('h1').waitFor();
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(500);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    report(over <= 0, `${p} ${size} no sideways scroll (${over})`);
    await scan(page, `${p} ${size}`);
    await page.screenshot({ path: `${out}/${p}-${size}.png`, fullPage: true });
    report(errors.length === 0, `${p} ${size} console clean ${errors.slice(0, 2).join(' | ').slice(0, 400)}`);
  }));
}));

const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
await page.goto(`${base}/ai-review`);
const confirm = page.getByRole('button', { name: 'Confirm and add to note' });
report(await confirm.isDisabled(), 'confirm is blocked before review');
report((await page.getByRole('button', { name: 'Accept', exact: true }).count()) === 3, 'unsourced finding offers no Accept');
await page.getByRole('button', { name: /Metformin, 9 Sep/ }).click();
await page.getByText('Status: active.').waitFor();
await page.waitForTimeout(300);
await scan(page, 'source drawer');
await page.screenshot({ path: `${out}/ai-source.png` });
await page.keyboard.press('Escape');
await page.getByRole('dialog').waitFor({ state: 'detached' });
await page.getByRole('button', { name: 'Correct', exact: true }).first().click();
await page.getByLabel('Correct this finding').fill('Latest blood pressure is 138/86 mmHg.');
await page.getByRole('button', { name: 'Save correction' }).click();
for (let i = 0; i < 2; i++) await page.getByRole('button', { name: 'Accept', exact: true }).first().click();
report(await confirm.isDisabled(), 'confirm stays blocked with one finding left');
await page.getByRole('button', { name: 'Reject', exact: true }).click();
await confirm.click();
report(await page.getByText('3 findings saved to the note').isVisible(), 'confirm saves 3, drops the rejected one');
report(await page.getByText('Corrected by Dr. Demo').isVisible(), 'correction stays visible after confirming');
await scan(page, 'confirmed summary');
await page.screenshot({ path: `${out}/ai-confirmed.png`, fullPage: true });

await page.goto(`${base}/components`);
await page.getByRole('heading', { level: 1 }).waitFor();
const drawn = await page.evaluate(() => { const i = getComputedStyle(document.querySelector('input[placeholder="Patient or reason"]')); const c = getComputedStyle(document.querySelector('input[type=checkbox]')); return [i.borderTopColor, c.borderTopColor, c.borderTopLeftRadius]; });
report(drawn[0] === 'rgb(131, 134, 163)' && drawn[1] === drawn[0] && drawn[2] === '5px', `controls use the token border, checkbox is square (${drawn.join(', ')})`);
const visit = page.getByRole('region', { name: 'Current visit' });
await visit.getByRole('button', { name: 'Pause' }).click();
const held = await visit.getByRole('timer').innerText();
await page.waitForTimeout(1300);
report(held === (await visit.getByRole('timer').innerText()) && (await visit.getByText('Visit paused').isVisible()), 'pause stops the visit timer');
await visit.getByRole('button', { name: 'End visit' }).click();
report(await visit.getByText('Visit ended').isVisible(), 'end visit closes the timer');
await page.getByLabel('Search').fill('zzz');
report(await page.getByText('No appointments match').isVisible(), 'filter shows empty state');
await page.getByRole('button', { name: 'Clear filters' }).click();
await page.getByRole('button', { name: 'Waiting', exact: true }).click();
await page.getByRole('button', { name: 'Waiting', exact: true }).click();
report((await page.getByRole('region', { name: /appointments/ }).locator('tbody tr').first().innerText()).includes('26 min'), 'table sorts by waiting time');
await page.getByLabel(/Systolic pressure/).fill('999');
report(await page.getByText('Enter a value from 60 to 260 mmHg').isVisible(), 'form explains an invalid value');
await browser.close();
console.log(failed ? `${failed} FAILED` : 'ALL PASSED');
process.exit(failed ? 1 : 0);
