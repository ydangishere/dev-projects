// End-to-end check of the clinical flow. Needs the dev server and Google Chrome. Uses the local model unless --no-model is given.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const base = process.argv.find((a) => a.startsWith('http')) ?? 'http://127.0.0.1:5180';
const useModel = !process.argv.includes('--no-model');
// The online demo replays saved model output and keeps its routes after #.
const online = base.includes('/medic-demo');
const at = (path) => (online ? `${base.replace(/\/$/, '')}/#/${path}` : `${base}/${path}`);
const out = 'artifacts/screenshots';
mkdirSync(out, { recursive: true });
const axe = readFileSync('node_modules/axe-core/axe.min.js', 'utf8');
let failed = 0;
const measured = {};
const report = (ok, msg) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); };
const browser = await chromium.launch({ channel: 'chrome' });

async function open(width, height, touch = false) {
  const ctx = await browser.newContext({ viewport: { width, height }, hasTouch: touch, reducedMotion: 'reduce' });
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(String(e)));
  return { page, errors };
}
async function look(page, name) {
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(250);
  const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  await page.evaluate(axe);
  const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] })).violations.map((x) => `${x.id}: ${x.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' ; ')}`));
  report(over <= 0 && !v.length, `${name}: accessible, no sideways scroll${over > 0 ? ` (overflow ${over})` : ''}${v.length ? '\n     ' + v.join('\n     ') : ''}`);
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
}
const btn = (page, name, exact = true) => page.getByRole('button', { name, exact });
/** Reviews every finding: accept what can be accepted, correct the first, reject what is blocked. */
async function reviewAll(page) {
  const panel = page.getByRole('region', { name: 'AI-drafted summary' });
  let blocked = 0;
  const total = await panel.getByRole('listitem').filter({ has: page.getByRole('button', { name: 'Reject' }) }).count();
  for (let i = 0; i < total; i++) {
    const item = panel.locator('.cc-findings > li').nth(i);
    if (await item.getByRole('button', { name: 'Accept' }).count()) await item.getByRole('button', { name: 'Accept' }).click();
    else { blocked++; await item.getByRole('button', { name: 'Reject' }).click(); }
  }
  return { panel, total, blocked };
}

async function mainFlow() {
  const { page, errors } = await open(1440, 900);
  await page.goto(base); await page.getByRole('heading', { level: 1 }).waitFor();
  measured.dashboardReadyMs = await page.evaluate(() => Math.round(performance.now()));
  await look(page, 'app-1-dashboard');
  const started = Date.now();
  report((await page.getByRole('region', { name: 'Next patient' }).innerText()).includes('Aisha Rahman'), 'urgent patient is next');

  await page.getByRole('link', { name: 'Appointments', exact: true }).click();
  await page.getByRole('button', { name: /^Linh Pham, .*Hypertension/ }).click();
  await look(page, 'app-2-appointments');
  await btn(page, 'Start visit').click();
  await page.getByRole('heading', { name: 'Consultation' }).waitFor();
  await btn(page, 'End visit').click();
  report(await page.getByText('Sign the note before ending the visit.').isVisible(), 'visit cannot end without a signed note');

  await btn(page, 'No known allergies').click();
  await page.getByText('None known').waitFor();
  await page.getByLabel('Systolic (mmHg)').fill('134'); await page.getByLabel('Diastolic (mmHg)').fill('150'); await btn(page, 'Save measurements').click();
  report(await page.getByText('Must be below systolic').isVisible(), 'impossible blood pressure is refused');
  await page.getByLabel('Diastolic (mmHg)').fill('84'); await page.getByLabel('Heart rate (bpm)').fill('72'); await btn(page, 'Save measurements').click();
  await page.getByText('134/84 mmHg').first().waitFor();

  if (!useModel) await page.route('**/ollama/**', (r) => r.abort());
  const t = Date.now();
  await btn(page, 'Draft summary').click();
  await btn(page, 'Confirm and add to note').waitFor({ timeout: 110_000 });
  measured.aiDraftMs = Date.now() - t;
  report(await btn(page, 'Confirm and add to note').isDisabled(), 'nothing can be saved before review');
  if (online) report(await page.getByText('Recorded AI output').isVisible() && await page.getByText(/has not read the 3 records added since: .*134\/84/).isVisible(), 'replayed summary is labelled and names the records it has not read');
  else {
    const simulated = await page.getByText('Simulated AI output').isVisible();
    report(simulated === !useModel, useModel ? 'summary came from the local model' : 'fallback is labelled as simulated');
  }
  await look(page, 'app-4-consultation');
  await page.locator('.cc-source').first().click();
  await page.getByText(/^Record .*Synthetic data/).waitFor();
  report(true, 'a citation opens its source');
  await page.keyboard.press('Escape'); await page.getByRole('dialog').waitFor({ state: 'detached' });
  const { panel, total, blocked } = await reviewAll(page);
  await btn(page, 'Confirm and add to note').click();
  await page.getByText(`${total - blocked} findings saved to the note`).waitFor();
  measured.aiFindings = total; measured.aiBlockedByChecks = blocked;
  report(await panel.getByText('clinician confirmed').isVisible(), `reviewed summary saved (${total} findings, ${blocked} blocked by checks)`);

  await page.getByLabel('Subjective').fill('Dizzy on standing in the morning for one week.');
  await btn(page, 'Sign note').click();
  report(await page.getByText('Write the assessment and plan before signing.').isVisible(), 'unsigned note explains what is missing');
  await page.getByLabel('Assessment').fill('Demo assessment written by the clinician.'); await page.getByRole('textbox', { name: 'Plan', exact: true }).fill('Demo plan written by the clinician.');
  await btn(page, 'Sign note').click();
  await page.getByRole('heading', { name: 'Treatment and follow-up' }).waitFor();

  await page.getByRole('textbox', { name: 'Decision' }).fill('Record home blood pressure for two weeks'); await btn(page, 'Add decision').click();
  await page.getByLabel('Done: Record home blood pressure for two weeks').waitFor();
  await page.getByLabel('Medication', { exact: true }).fill('Metformin');
  report(await page.getByText('Metformin is already active').isVisible(), 'duplicate medication is flagged');
  await page.getByLabel('Medication', { exact: true }).fill('Demo tablet'); await page.getByLabel('Dose and frequency').fill('10 mg once daily'); await btn(page, 'Add record').click();
  await btn(page, 'Mark Demo tablet as stopped').waitFor();
  await page.getByLabel('New task').fill('Review home readings'); await btn(page, 'Create task').click();
  await page.getByLabel('Complete: Review home readings').waitFor();
  await page.getByLabel('Complete: Ask about dizziness reported by message').click();
  await page.getByText('1 of 3 decisions and tasks done').waitFor();
  await page.getByLabel('Add what the patient said').fill('The plan is clear.'); await btn(page, 'Save feedback').click();
  await page.locator('.pg-quotes').getByText('The plan is clear.').waitFor();
  await btn(page, 'Book follow-up').click();
  await page.getByRole('dialog').getByRole('textbox', { name: 'Time' }).click(); await page.getByRole('option', { name: '10:00' }).click();
  await look(page, 'app-5b-booking');
  await page.getByRole('dialog').getByRole('button', { name: 'Book appointment' }).click();
  await page.getByRole('dialog').waitFor({ state: 'detached' });
  await look(page, 'app-5-treatment');
  await btn(page, 'Complete visit').click();
  await page.getByRole('heading', { name: 'Visit complete' }).waitFor();
  measured.flowMs = Date.now() - started;
  await look(page, 'app-6-complete');

  await page.reload(); await page.getByRole('heading', { name: 'Visit complete' }).waitFor();
  report(await page.getByText('AI-drafted findings, each reviewed').isVisible(), 'everything survives a reload');
  await page.getByRole('link', { name: 'Back to dashboard' }).click();
  const row = page.getByRole('row', { name: /Linh Pham/ }).getByText('Completed'); await row.waitFor();
  report(await row.isVisible(), 'dashboard shows the visit as completed');
  report(await page.getByLabel('Complete: Review home readings').isVisible(), 'new task reached the dashboard');
  report(!errors.filter((e) => useModel || !/ERR_FAILED/.test(e)).length, `console clean ${errors.slice(0, 2).join(' | ').slice(0, 400)}`);
}

async function appointmentRules() {
  const { page, errors } = await open(1440, 900);
  await page.goto(at('patients/marcus'));
  await look(page, 'app-3-patient');
  await btn(page, 'Check in').click(); await btn(page, 'Start visit').click();
  await page.getByRole('heading', { name: 'Consultation' }).waitFor();
  await page.getByRole('link', { name: 'Treatment and follow-up' }).click();
  report(await btn(page, 'Complete visit').isDisabled(), 'visit cannot be completed without a signed note');
  await page.getByLabel('Medication', { exact: true }).fill('Amoxicillin'); await page.getByLabel('Dose and frequency').fill('500 mg');
  report((await page.getByText('Recorded allergy: Penicillin').isVisible()) && (await btn(page, 'Add record').isDisabled()), 'allergy match blocks the entry until reviewed');
  await page.getByLabel('I have reviewed this allergy').check();
  report(await btn(page, 'Add record').isEnabled(), 'clinician can continue after reviewing the allergy');
  await page.goto(at('appointments')); await btn(page, 'Next week').click(); await btn(page, 'This week').click();
  await page.getByText('List', { exact: true }).click();
  await btn(page, /^Details for Grace Lim/, false).click();
  await btn(page, 'Reschedule').click();
  await page.getByRole('dialog').getByLabel('Date').fill(await page.evaluate(() => { const d = new Date(); d.setDate(d.getDate() + 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; }));
  await page.getByRole('dialog').getByRole('textbox', { name: 'Time' }).click();
  report(await page.getByRole('option', { name: '09:00, booked' }).getAttribute('data-combobox-disabled') !== null, 'booked times cannot be chosen');
  await page.getByRole('option', { name: '12:00', exact: true }).click(); await btn(page, 'Move appointment').click();
  await page.getByRole('dialog').waitFor({ state: 'detached' });
  report(await page.getByRole('complementary', { name: 'Appointment details' }).getByText('12:00 to 12:30').isVisible(), 'appointment moves to the new time');
  await btn(page, 'Cancel appointment').click();
  await page.getByRole('complementary', { name: 'Appointment details' }).getByText('Cancelled').waitFor();
  report(true, 'appointment can be cancelled');
  await page.goto(at('patients')); await page.getByLabel('Search').waitFor(); await page.waitForTimeout(300);
  const edge = await page.getByLabel('Search').evaluate((e) => getComputedStyle(e).borderTopColor);
  report(edge === 'rgb(131, 134, 163)', `input border uses the design token (${edge})`);
  await page.getByLabel('Search').fill('asthma');
  report((await page.getByText('1 of 8 patients').isVisible()), 'patients can be found by condition');
  await page.goto(at('patients/nobody')); report(await page.getByText('Patient not found').isVisible(), 'unknown patient is explained');
  report(!errors.length, `rules: console clean ${errors.slice(0, 2).join(' | ').slice(0, 400)}`);
}

async function tablet() {
  const { page, errors } = await open(820, 1180, true);
  await page.route('**/ollama/**', (r) => r.abort());
  for (const [path, name] of [['', 'dashboard'], ['appointments', 'appointments'], ['patients', 'patients'], ['patients/linh', 'patient']]) { await page.goto(at(path)); await page.getByRole('heading', { level: 1 }).waitFor(); await look(page, `app-tablet-${name}`); }
  await page.goto(at('')); await page.getByRole('region', { name: 'Next patient' }).getByRole('button', { name: 'Start visit' }).click();
  await btn(page, 'Draft summary').click(); await page.getByText(online ? 'Recorded AI output' : 'Simulated AI output').waitFor();
  report(true, online ? 'replayed output is labelled as recorded' : 'with the model unreachable, output is labelled as simulated');
  await look(page, 'app-tablet-consultation');
  await page.getByRole('link', { name: 'Treatment and follow-up' }).click(); await page.getByRole('heading', { level: 1, name: 'Treatment' }).waitFor(); await look(page, 'app-tablet-treatment');
  report(!errors.filter((e) => !/ERR_FAILED/.test(e)).length, `tablet: console clean ${errors.slice(0, 2).join(' | ').slice(0, 300)}`);
}

await Promise.all([['main flow', mainFlow], ['appointment rules', appointmentRules], ['tablet', tablet]].map(([n, f]) => f().catch((e) => report(false, `${n} stopped: ${String(e).slice(0, 700)}`))));
await browser.close();
writeFileSync('artifacts/flow-measurements.json', JSON.stringify({ date: new Date().toISOString(), model: useModel, ...measured }, null, 2));
console.log(JSON.stringify(measured), failed ? `${failed} FAILED` : 'ALL PASSED');
process.exit(failed ? 1 : 0);
