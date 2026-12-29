import { MockClient } from '@medplum/mock';
import { describe, expect, it } from 'vitest';
import recordings from '../src/ai/recorded.json';
import { type Recording, replay } from '../src/ai/recorded';
import { buildRequest, mentions, parseReply, simulate } from '../src/ai/summary';
import { canAccept, certaintyOf, type Finding, givesAdvice, unmatched } from '../src/components/aiReview';
import { allergyMatch, arrivedAt, chartOf, encounterFor, gaps, latest, sourcesOf, standing, toRecords, TYPES, waitingQueue } from '../src/data/chart';
import { ageOn, isoDay, startOfWeek } from '../src/data/dates';
import { buildSeed, CODES, DOCTOR_ID, people } from '../src/data/seed';
import { createAppointment, createEncounter, updateEncounterStatus } from '../src/medplum/encounter';

const now = new Date(2026, 11, 29, 10, 10);
const records = toRecords(buildSeed(now));
const chart = (id: string) => chartOf(records, id);

describe('synthetic data', () => {
  it('has unique ids and only known references', () => {
    const all = buildSeed(now), ids = new Set(all.map((r) => `${r.resourceType}/${r.id}`));
    expect(ids.size).toBe(all.length);
    for (const [, ref] of JSON.stringify(all).matchAll(/"reference":"([^"]+)"/g)) expect(ids).toContain(ref);
  });
  it('never double-books the doctor, at any hour', () => {
    for (let h = 0; h < 24; h++) {
      const a = toRecords(buildSeed(new Date(2026, 11, 29, h, 40))).Appointment.filter((x) => x.status !== 'cancelled').map((x) => x.start);
      expect(new Set(a).size).toBe(a.length);
    }
  });
});

describe('chart rules', () => {
  it('lists what is missing for each patient', () => {
    expect(gaps(chart('linh'), now)).toEqual(['Allergy status', 'Smoking status', 'Kidney function in the past 12 months']);
    expect(gaps(chart('marcus'), now)).toEqual([]);
    expect(gaps(chart('peter'), now)).toContain('Medication list');
  });
  it('puts urgent patients first in the queue', () => expect(waitingQueue(records).map((q) => q.appointment.id)).toEqual(['today-4', 'today-3']));
  it('compares with a recorded goal or range, and stays silent without one', () => {
    expect(standing(latest(chart('linh'), CODES.bp)!, chart('linh'))?.label).toBe('Above goal');
    expect(standing(latest(chart('aisha'), CODES.bp)!, chart('aisha'))).toBeUndefined();
    expect(standing(latest(chart('linh'), CODES.a1c)!)?.label).toBe('Above range');
  });
  it('matches a medication against recorded allergies', () => {
    expect(allergyMatch(chart('marcus'), 'Amoxicillin 500')).toBe('Penicillin');
    expect(allergyMatch(chart('marcus'), 'Lisinopril')).toBeUndefined();
    expect(allergyMatch(chart('aisha'), 'Amoxicillin')).toBeUndefined();
  });
  it('handles birthdays and week starts', () => {
    expect(ageOn('1968-12-30', now)).toBe(57); expect(ageOn('1968-12-29', now)).toBe(58);
    expect(isoDay(startOfWeek(new Date(2026, 11, 27)))).toBe('2026-12-21');
  });
});

describe('AI guardrails', () => {
  const sources = sourcesOf(chart('linh'));
  const find = (part: string) => sources.find((s) => s.id.endsWith(part))!;
  const f = (text: string, ...ids: string[]): Finding => ({ id: 'x', text, certainty: 'documented', sourceIds: ids.map((i) => find(i).id), decision: 'pending' });
  it('blocks a wrong number or date even when the right record is cited', () => {
    expect(canAccept(f('Blood pressure was 158/96 mmHg on 12 Aug 2026.', 'bp-1'), sources)).toBe(true);
    const wrong = f('Blood pressure was 158/96 mmHg on 8 Sep 2026.', 'bp-1');
    expect(unmatched(wrong, sources)).toEqual(['8', 'sep']);
    expect(certaintyOf(wrong, sources)).toBe('mismatch');
    expect(canAccept(wrong, sources)).toBe(false);
  });
  it('does not mistake ordinary words for months', () => expect(canAccept(f('Blood pressure decreased from 158/96 to 138/86 mmHg.', 'bp-1', 'bp-6'), sources)).toBe(true));
  it('blocks reassuring claims the cited record does not make', () => {
    expect(certaintyOf(f('Patient has no known allergies.', 'med-1'), sources)).toBe('mismatch');
    expect(certaintyOf(f('Blood pressure 138/86 mmHg is normal.', 'bp-6'), sources)).toBe('mismatch');
    const aisha = sourcesOf(chart('aisha')), none = aisha.find((s) => s.kind === 'Allergy')!;
    expect(certaintyOf({ ...f('Patient has no known allergies.'), sourceIds: [none.id] }, aisha)).toBe('documented');
  });
  it('shows what only the patient said as limited evidence', () => expect(certaintyOf(f('Feels dizzy on standing.', 'msg-1'), sources)).toBe('limited'));
  it('blocks advice', () => {
    for (const t of ['Patient should increase the dose.', 'Consider adding losartan.', 'This suggests poor control.']) expect(givesAdvice(t), t).toBe(true);
    for (const t of ['Reports taking metformin once daily.', 'Dose raised to 20 mg by another clinic.']) expect(givesAdvice(t), t).toBe(false);
    expect(canAccept(f('Consider a higher dose.', 'bp-1'), sources)).toBe(false);
  });
  it('drops invented references, leaving the finding unsourced', () => {
    const [x] = parseReply(JSON.stringify({ findings: [{ text: 'Has gout.', references: ['R99'], certainty: 'documented' }] }), sources);
    expect(certaintyOf(x, sources)).toBe('unsupported');
  });
  it('keeps record references out of the sentence', () => {
    const text = (t: string) => parseReply(JSON.stringify({ findings: [{ text: t, references: ['R1'], certainty: 'documented' }] }), sources)[0].text;
    expect(text('Never smoker. R1, R2')).toBe('Never smoker.');
    expect(text('Taken once daily (R1).')).toBe('Taken once daily.');
    expect(text('Recorded in R1.')).toBe('Recorded in the condition.');
  });
  it('finds notes that mention an active medication', () => {
    expect(mentions(sources).map((m) => [m.medication.title, m.other.kind])).toEqual([['Metformin', 'Visit note']]);
    expect(mentions(sourcesOf(chart('hana')))).toEqual([]);
  });
  it('rejects an unusable reply', () => { for (const bad of ['', 'hello', '{}', '{"findings":[]}']) expect(() => parseReply(bad, sources)).toThrow(); });
  it('sends no name, phone or birth date to the model', () => {
    for (const p of people) { const sent = JSON.stringify(buildRequest('x', sourcesOf(chart(p.id)))); for (const s of [...p.name.split(' '), p.phone, p.birth]) expect(sent).not.toContain(s); }
  });
  it('simulated output passes its own checks', () => { for (const p of people) { const s = sourcesOf(chart(p.id)); for (const x of simulate(s)) expect(canAccept(x, s), x.text).toBe(true); } });
});

it('runs an appointment from booking to completion through the Medplum client', async () => {
  const m = new MockClient({ seedDefaultData: false, cacheTime: 0 });
  for (const r of buildSeed(now)) await m.createResource(r);
  const doctor = await m.readResource('Practitioner', DOCTOR_ID), patient = await m.readResource('Patient', 'hana');
  const a = await createAppointment(m, now, new Date(+now + 1800000), patient, doctor, 'Test');
  const e = await createEncounter(m, { reference: 'Patient/hana' }, a, doctor);
  const read = async () => toRecords((await Promise.all(TYPES.map((t) => m.searchResources(t, '_count=1000', { cache: 'no-cache' })))).flat());
  const seen: unknown[] = [];
  for (const s of ['arrived', 'in-progress', 'finished'] as const) { await updateEncounterStatus(m, e.id, a.id, s); seen.push((await read()).Appointment.find((x) => x.id === a.id)?.status); }
  expect(seen).toEqual(['arrived', 'checked-in', 'fulfilled']);
  const done = encounterFor(await read(), a.id);
  expect(done?.statusHistory?.map((h) => h.status)).toEqual(['arrived', 'in-progress', 'finished']);
  expect(done?.period?.start && done.period.end && arrivedAt(done)).toBeTruthy();
});

describe('recorded output for the online demo', () => {
  const on = (day: Date, id: string) => chartOf(toRecords(buildSeed(day)), id);
  const all = recordings as Recording[];
  it('covers every patient and still fits their records', () => { for (const p of people) expect(all.some((r) => r.patient === p.id && replay(on(new Date(), p.id), r.reason)), p.id).toBe(true); });
  it('gives the same verdicts whatever day the demo is opened', () => {
    for (const r of all) {
      const verdicts = [new Date(2026, 11, 29, 10), new Date(2027, 1, 3, 10), new Date(2027, 5, 30, 10), new Date(2028, 1, 29, 10)].map((day) => { const x = replay(on(day, r.patient), r.reason)!; expect(x.findings.map((f) => f.text).join()).not.toContain('{{'); return x.findings.map((f) => canAccept(f, x.sources)); });
      for (const v of verdicts) expect(v, r.patient).toEqual(verdicts[0]);
    }
  });
  it('names new records and refuses a changed one', () => {
    const c = on(new Date(), 'linh'), reason = 'Hypertension follow-up', bp = c.observations.find((o) => o.id === 'linh-bp-6')!;
    expect(replay({ ...c, observations: [...c.observations, { ...bp, id: 'new' }] }, reason)!.added.map((s) => s.id)).toEqual(['Observation/new']);
    expect(replay({ ...c, medications: c.medications.map((m) => ({ ...m, status: 'stopped' as const })) }, reason)).toBeUndefined();
    expect(replay(c, 'Something else')).toBeUndefined();
  });
});
