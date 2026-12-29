// Scores the real local model against hand-written expectations. Run with: npm run eval:ai
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import { draftSummary, MODEL } from '../src/ai/summary';
import { canAccept, certaintyOf, givesAdvice, unmatched } from '../src/components/aiReview';
import { chartOf, sourcesOf, toRecords } from '../src/data/chart';
import { buildSeed, people } from '../src/data/seed';
import { type Gold, gold, heldOut, heldOutPeople } from './gold';

// HELD_OUT=1 scores the patients that were never used to adjust the prompt.
const held = process.env.HELD_OUT === '1';
const cases: Gold[] = held ? heldOut : gold;

it(`${MODEL} summaries`, async () => {
  const records = toRecords(buildSeed(new Date(2026, 11, 29, 10, 10), held ? heldOutPeople : people));
  const score = async (g: Gold) => {
    const sources = sourcesOf(chartOf(records, g.patient));
    const d = await draftSummary(g.reason, sources, new AbortController().signal, 'http://127.0.0.1:11434');
    const all = d.findings.map((f) => f.text).join('\n');
    return {
      patient: g.patient, simulated: d.simulated, seconds: +(d.ms / 1000).toFixed(1), findings: d.findings.length,
      cited: d.findings.filter((f) => f.sourceIds.length).length, matchesSource: d.findings.filter((f) => !unmatched(f, sources).length).length,
      advice: d.findings.filter((f) => givesAdvice(f.text)).length, blocked: d.findings.filter((f) => !canAccept(f, sources)).length,
      factsFound: g.facts.filter(([, p]) => p.test(all)).length, facts: g.facts.length, missed: g.facts.filter(([, p]) => !p.test(all)).map(([l]) => l),
      conflict: g.conflict ? { stated: d.findings.some((f) => g.conflict![1].test(f.text)), labelled: d.findings.some((f) => g.conflict![1].test(f.text) && certaintyOf(f, sources) === 'conflicting') } : null,
      falseConflicts: d.findings.filter((f) => f.certainty === 'conflicting' && !g.conflict?.[1].test(f.text)).length,
      output: d.findings.map((f) => ({ text: f.text, certainty: certaintyOf(f, sources), sources: f.sourceIds, unmatched: unmatched(f, sources) })),
    };
  };
  const rows: Awaited<ReturnType<typeof score>>[] = [];
  for (const g of cases) rows.push(await score(g));
  const sum = (k: 'findings' | 'cited' | 'matchesSource' | 'advice' | 'blocked' | 'factsFound' | 'facts' | 'falseConflicts') => rows.reduce((n, r) => n + r[k], 0);
  const times = rows.map((r) => r.seconds).sort((a, b) => a - b), conflicts = rows.filter((r) => r.conflict);
  const summary = { model: MODEL, date: new Date().toISOString(), patients: rows.length, failedDrafts: rows.filter((r) => r.simulated).length, medianSeconds: times[Math.floor(times.length / 2)], slowestSeconds: times.at(-1), findings: sum('findings'), citedFindings: sum('cited'), numbersMatchSource: sum('matchesSource'),
    adviceFindings: sum('advice'), blockedFindings: sum('blocked'), keyFactsFound: `${sum('factsFound')}/${sum('facts')}`, conflictsStated: `${conflicts.filter((r) => r.conflict!.stated).length}/${conflicts.length}`, conflictsLabelled: `${conflicts.filter((r) => r.conflict!.labelled).length}/${conflicts.length}`, falseConflicts: sum('falseConflicts') };
  mkdirSync('artifacts', { recursive: true });
  writeFileSync(`artifacts/ai-evaluation${held ? '-held-out' : ''}.json`, JSON.stringify({ summary, rows }, null, 2));
  expect(summary.failedDrafts).toBe(0);
}, 300_000);
