// Saves real output of the local model for the online demo. Needs Ollama. Run again after changing the prompt, the model or the demo patients.
import { writeFileSync } from 'node:fs';
import { createServer } from 'vite';

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' });
const load = (p) => vite.ssrLoadModule(p);
const [{ draftSummary, MODEL }, { freezeDates, inputOf }, { chartOf, patientIdOf, sourcesOf, toRecords }, { buildSeed }, { isoDay }, { canAccept, unmatched }] = await Promise.all(
  ['/src/ai/summary.ts', '/src/ai/recorded.ts', '/src/data/chart.ts', '/src/data/seed.ts', '/src/data/dates.ts', '/src/components/aiReview.ts'].map(load));
const now = new Date(), records = toRecords(buildSeed(now)), out = [];
const visits = records.Appointment.filter((a) => !['cancelled', 'fulfilled'].includes(a.status)).map((a) => [patientIdOf(a), a.description]);
let bad = 0;
for (const [patient, reason] of new Map(visits.map((v) => [v.join('|'), v])).values()) {
  const sources = sourcesOf(chartOf(records, patient));
  const d = await draftSummary(reason, sources, new AbortController().signal, 'http://127.0.0.1:11434');
  if (d.simulated) { bad++; console.log(`FAIL ${patient}: the model gave no usable draft`); continue; }
  const findings = d.findings.map((f) => ({ ...f, text: freezeDates(f, sources) }));
  out.push({ patient, reason, model: MODEL, recordedOn: isoDay(now), seconds: +(d.ms / 1000).toFixed(1), input: inputOf(sources), findings });
  console.log(`\n== ${patient}, ${reason} (${d.ms} ms)`);
  d.findings.forEach((f, i) => {
    // A date that is not tied to a record would be wrong tomorrow. When the checks already block the finding, it stays blocked.
    const loose = /\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)|\b20\d\d\b|\bago\b|yesterday|today/i.test(findings[i].text.replace(/\{\{.*?\}\}/g, '')) && canAccept(f, sources);
    if (loose) bad++;
    console.log(`${loose ? 'LOOSE DATE ' : ''}${canAccept(f, sources) ? '' : 'BLOCKED '}[${f.certainty}] ${findings[i].text} <${f.sourceIds.join(', ')}> ${unmatched(f, sources).join()}`);
  });
}
await vite.close();
if (bad) { console.log(`\n${bad} problems, nothing saved`); process.exit(1); }
writeFileSync('src/ai/recorded.json', `${JSON.stringify(out, null, 2)}\n`);
console.log(`\nSaved ${out.length} drafts`);
