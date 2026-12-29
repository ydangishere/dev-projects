/** Read-only views of a patient's FHIR records. Pure functions: no UI, no network. */
import { formatHumanName, type WithId } from '@medplum/core';
import type { Appointment, Encounter, Observation, Patient, Practitioner, QuestionnaireResponse, Reference, Resource, ResourceType } from '@medplum/fhirtypes';
import type { SourceRecord } from '../components/aiReview';
import type { StatusTone } from '../design/tokens';
import { ageOn, fmtDate, toDate } from './dates';
import { CODES } from './seed';

export const TYPES = ['Practitioner', 'Patient', 'Condition', 'AllergyIntolerance', 'MedicationRequest', 'Observation', 'Goal', 'Encounter', 'QuestionnaireResponse', 'Communication', 'Appointment', 'Task', 'CarePlan', 'ClinicalImpression', 'Provenance'] as const satisfies readonly ResourceType[];
export type Type = (typeof TYPES)[number];
export type Of<K extends Type> = WithId<Extract<Resource, { resourceType: K }>>;
export type Records = { [K in Type]: Of<K>[] };

export const toRecords = (all: Resource[]) => Object.fromEntries(TYPES.map((t) => [t, all.filter((r) => r.resourceType === t)])) as unknown as Records;
export const nameOf = (p?: Patient | Practitioner) => (p?.name?.[0] ? formatHumanName(p.name[0]) : 'Unknown');
export const describe = (p: Patient, now = new Date()) => `${ageOn(p.birthDate, now)} years, ${p.gender ?? 'sex not recorded'}`;
export const patientIdOf = (a: Appointment) => a.participant.find((x) => x.actor?.reference?.startsWith('Patient/'))?.actor?.reference?.slice(8) ?? '';
export const refersTo = (ref: Reference | undefined, type: ResourceType, id: string) => ref?.reference === `${type}/${id}`;
export const encounterFor = (r: Records, appointmentId: string) => r.Encounter.find((e) => e.appointment?.some((a) => refersTo(a, 'Appointment', appointmentId)));
export const arrivedAt = (e?: Encounter) => e?.statusHistory?.findLast((h) => h.status === 'arrived')?.period?.start;

export const apptStatus: Partial<Record<Appointment['status'], { label: string; tone: StatusTone }>> = {
  booked: { label: 'Scheduled', tone: 'neutral' }, arrived: { label: 'Waiting', tone: 'warning' }, 'checked-in': { label: 'In consultation', tone: 'info' },
  fulfilled: { label: 'Completed', tone: 'success' }, cancelled: { label: 'Cancelled', tone: 'neutral' }, noshow: { label: 'Did not attend', tone: 'neutral' },
};

/** Urgent first, then longest wait. */
export function waitingQueue(r: Records) {
  return r.Appointment.filter((a) => a.status === 'arrived').map((a) => ({ appointment: a, encounter: encounterFor(r, a.id), since: arrivedAt(encounterFor(r, a.id)) ?? a.start! }))
    .sort((a, b) => (a.appointment.priority ?? 9) - (b.appointment.priority ?? 9) || +toDate(a.since) - +toDate(b.since));
}

const mine = <T extends { subject?: Reference }>(list: T[], id: string) => list.filter((x) => refersTo(x.subject, 'Patient', id));
const byDate = <T,>(list: T[], date: (x: T) => string | undefined) => [...list].sort((a, b) => +toDate(date(a)) - +toDate(date(b)));

export type Chart = ReturnType<typeof chartOf>;
export function chartOf(r: Records, id: string) {
  return {
    patient: r.Patient.find((p) => p.id === id),
    conditions: byDate(mine(r.Condition, id), (c) => c.recordedDate),
    allergies: r.AllergyIntolerance.filter((a) => refersTo(a.patient, 'Patient', id)),
    medications: mine(r.MedicationRequest, id),
    observations: byDate(mine(r.Observation, id), (o) => o.effectiveDateTime),
    goals: mine(r.Goal, id),
    encounters: byDate(mine(r.Encounter, id), (e) => e.period?.start),
    notes: byDate(mine(r.QuestionnaireResponse, id), (n) => n.authored),
    messages: byDate(mine(r.Communication, id), (m) => m.sent),
    tasks: byDate(r.Task.filter((t) => refersTo(t.for, 'Patient', id)), (t) => t.restriction?.period?.end),
    plan: mine(r.CarePlan, id).at(-1),
    appointments: byDate(r.Appointment.filter((a) => patientIdOf(a) === id), (a) => a.start),
  };
}

export const codeOf = (o: Observation) => o.code.coding?.[0]?.code;
export const series = (c: Chart, code: string) => c.observations.filter((o) => codeOf(o) === code);
export const latest = (c: Chart, code: string) => series(c, code).at(-1);
export const part = (o: Observation | undefined, code: string) => o?.component?.find((x) => x.code.coding?.[0]?.code === code)?.valueQuantity?.value;
export const bpText = (o: Observation) => `${part(o, CODES.systolic)}/${part(o, CODES.diastolic)}`;
export const bpGoal = (c: Chart) => {
  const t = (code: string) => c.goals.flatMap((g) => g.target ?? []).find((x) => x.measure?.coding?.[0]?.code === code)?.detailQuantity?.value;
  const s = t(CODES.systolic), d = t(CODES.diastolic);
  return s !== undefined && d !== undefined ? { s, d } : undefined;
};
/** Compares a result with the range or goal stored in the record. Returns nothing when neither exists. */
export function standing(o: Observation, c?: Chart): { tone: StatusTone; label: string } | undefined {
  if (codeOf(o) === CODES.bp) {
    const g = c && bpGoal(c); if (!g) return undefined;
    return part(o, CODES.systolic)! > g.s || part(o, CODES.diastolic)! > g.d ? { tone: 'warning', label: 'Above goal' } : { tone: 'success', label: 'At goal' };
  }
  const v = o.valueQuantity?.value, r = o.referenceRange?.[0]; if (v === undefined || !r) return undefined;
  if (r.high?.value !== undefined && v > r.high.value) return { tone: 'warning', label: 'Above range' };
  if (r.low?.value !== undefined && v < r.low.value) return { tone: 'warning', label: 'Below range' };
  return { tone: 'success', label: 'In range' };
}
export const rangeText = (o: Observation) => {
  const r = o.referenceRange?.[0], lo = r?.low?.value, hi = r?.high?.value;
  return lo !== undefined && hi !== undefined ? `${lo} to ${hi}` : hi !== undefined ? `up to ${hi}` : lo !== undefined ? `${lo} or more` : '';
};
export const valueText = (o: Observation) => (codeOf(o) === CODES.bp ? `${bpText(o)} mmHg` : o.valueQuantity ? `${o.valueQuantity.value} ${o.valueQuantity.unit}` : (o.valueCodeableConcept?.text ?? 'No value'));

export const NOTE_FIELDS = [['subjective', 'Subjective'], ['objective', 'Objective'], ['assessment', 'Assessment'], ['plan', 'Plan']] as const;
export const noteField = (n: QuestionnaireResponse | undefined, id: string) => n?.item?.find((i) => i.linkId === id)?.answer?.[0]?.valueString ?? '';
export const noteText = (n: QuestionnaireResponse) => NOTE_FIELDS.map(([id, label]) => [label, noteField(n, id)]).filter(([, t]) => t).map(([l, t]) => `${l}: ${t}`).join(' ');

/** What is missing from the record. Rules, not AI: the same record always gives the same list. */
export function gaps(c: Chart, now = new Date()): string[] {
  const has = (text: string) => c.conditions.some((x) => x.code?.text === text);
  const within = (code: string, months: number) => { const o = latest(c, code); const from = new Date(now); from.setMonth(from.getMonth() - months); return !!o && toDate(o.effectiveDateTime) >= from; };
  const out: string[] = [];
  if (!c.allergies.length) out.push('Allergy status');
  if (!latest(c, CODES.smoking)) out.push('Smoking status');
  if (!c.conditions.length) out.push('Medical history');
  if (!c.medications.length) out.push('Medication list');
  if ((has('Hypertension') || has('Type 2 diabetes')) && !within(CODES.egfr, 12)) out.push('Kidney function in the past 12 months');
  if (has('Type 2 diabetes') && !within(CODES.a1c, 6)) out.push('HbA1c in the past 6 months');
  if (!within(CODES.weight, 12)) out.push('Weight in the past 12 months');
  return out;
}

/** The records an AI summary may use and cite: first, previous and latest value of each measure, plus the current lists and recent text. */
export function sourcesOf(c: Chart): SourceRecord[] {
  const out: SourceRecord[] = [];
  const add = (r: Resource, kind: string, title: string, date: string | undefined, excerpt: string) => out.push({ id: `${r.resourceType}/${r.id}`, kind, title, date: fmtDate(date), excerpt });
  c.conditions.forEach((x) => add(x, 'Condition', x.code?.text ?? 'Condition', x.recordedDate, `${x.code?.text}. Status: active.`));
  c.allergies.forEach((x) => add(x, 'Allergy', x.code?.text ?? 'Allergy', x.recordedDate, x.reaction ? `Allergy to ${x.code?.text}. Reaction: ${x.reaction[0].manifestation[0].text}.` : `${x.code?.text}.`));
  c.medications.forEach((x) => add(x, 'Medication record', x.medicationCodeableConcept?.text ?? 'Medication', x.authoredOn, `${x.medicationCodeableConcept?.text} ${x.dosageInstruction?.[0]?.text ?? ''}. Status: ${x.status}.`));
  for (const code of [CODES.bp, CODES.pulse, CODES.a1c, CODES.egfr, CODES.ldl, CODES.weight, CODES.smoking]) {
    const s = series(c, code);
    for (const o of new Set([s[0], s.at(-2), s.at(-1)])) if (o) add(o, rangeText(o) && code !== CODES.pulse ? 'Lab result' : 'Observation', o.code.text ?? 'Observation', o.effectiveDateTime, `${o.code.text}: ${valueText(o)}.${rangeText(o) ? ` Reference range ${rangeText(o)}.` : ''}`);
  }
  c.notes.filter((n) => n.status === 'completed').slice(-3).forEach((n) => add(n, 'Visit note', 'Visit note', n.authored, noteText(n)));
  c.messages.slice(-3).forEach((m) => add(m, 'Patient message', 'Patient message', m.sent, m.payload?.[0]?.contentString ?? ''));
  return out;
}

/** Demo-sized list of related names. A real system needs a maintained drug database. */
const RELATED: Record<string, string[]> = { penicillin: ['amoxicillin', 'ampicillin'], ibuprofen: ['naproxen', 'diclofenac', 'aspirin'], 'sulfa drugs': ['sulfamethoxazole', 'sulfasalazine'] };
export function allergyMatch(c: Chart, medication: string): string | undefined {
  const m = medication.trim().toLowerCase(); if (m.length < 3) return undefined;
  return c.allergies.map((a) => a.code?.text ?? '').find((a) => { const k = a.toLowerCase(); return k !== 'no known allergies' && [k, ...(RELATED[k] ?? [])].some((x) => m.includes(x) || x === m); });
}
