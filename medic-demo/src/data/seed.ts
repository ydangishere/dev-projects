import type {
  AllergyIntolerance, Appointment, Communication, Condition, Encounter, Goal, MedicationRequest, Observation, Patient, Practitioner,
  QuestionnaireResponse, Resource, Task,
} from '@medplum/fhirtypes';
import { addDays, isoDay } from './dates';

/** Everything here is invented. No real patient is described. Dates move with `now` so the demo always has a "today". */
export const DOCTOR_ID = 'dr-demo';
export const LOINC = 'http://loinc.org';
export const CODES = {
  bp: '85354-9', systolic: '8480-6', diastolic: '8462-4', pulse: '8867-4', a1c: '4548-4', egfr: '98979-8', ldl: '13457-7', weight: '29463-7', smoking: '72166-2',
} as const;

export interface Person {
  id: string; name: string; sex: 'female' | 'male'; birth: string; phone: string;
  conditions?: [string, number][]; allergies?: [string, string][] | 'none';
  meds?: [name: string, dose: string, daysAgo: number, status?: 'active' | 'stopped'][];
  bp?: [daysAgo: number, sys: number, dia: number][]; pulse?: [number, number][]; a1c?: [number, number][]; egfr?: [number, number][]; ldl?: [number, number][]; weight?: [number, number][];
  smoking?: [number, string]; goal?: [number, number]; notes?: [number, string, string][]; messages?: [number, string][];
}

export const people: Person[] = [
  { id: 'linh', name: 'Linh Pham', sex: 'female', birth: '1968-05-14', phone: '555 0101',
    conditions: [['Hypertension', 1030], ['Type 2 diabetes', 640]],
    meds: [['Metformin', '500 mg twice daily', 111], ['Amlodipine', '5 mg once daily', 139]],
    bp: [[139, 158, 96], [111, 152, 94], [76, 146, 90], [48, 149, 91], [27, 142, 88], [7, 138, 86]], pulse: [[27, 78], [7, 74]], a1c: [[27, 7.6]], weight: [[139, 71.5], [27, 70.2]], goal: [130, 80],
    notes: [[27, 'Hypertension follow-up', 'Reports taking metformin once daily since October because of stomach upset. Home blood pressure readings between 135 and 145 systolic. No chest pain.']],
    messages: [[3, 'I feel a little dizzy when I stand up in the morning. It started last week.']] },
  { id: 'marcus', name: 'Marcus Hale', sex: 'male', birth: '1982-02-03', phone: '555 0102',
    conditions: [['Type 2 diabetes', 900]], allergies: [['Penicillin', 'Rash']], meds: [['Metformin', '1000 mg twice daily', 300]],
    bp: [[180, 128, 82], [90, 126, 80]], pulse: [[90, 70]], a1c: [[270, 8.4], [180, 7.9], [90, 7.2]], egfr: [[90, 92]], weight: [[180, 94], [90, 91.5]], smoking: [180, 'Former smoker'], goal: [130, 80],
    notes: [[90, 'Diabetes review', 'Walking 30 minutes most days. No low blood sugar episodes reported.']] },
  { id: 'aisha', name: 'Aisha Rahman', sex: 'female', birth: '1959-09-21', phone: '555 0103',
    conditions: [['Hypertension', 2400], ['High cholesterol', 1500]], allergies: 'none', meds: [['Atorvastatin', '20 mg once daily', 700], ['Losartan', '50 mg once daily', 700]],
    bp: [[200, 136, 84], [60, 144, 88]], pulse: [[60, 82]], ldl: [[400, 3.9], [60, 2.8]], egfr: [[60, 71]], weight: [[60, 66]], smoking: [200, 'Never smoker'],
    notes: [[60, 'Routine review', 'Reports chest tightness when climbing stairs, twice in the past month. Lasts about 5 minutes and settles with rest.']] },
  { id: 'tomas', name: 'Tomas Varga', sex: 'male', birth: '1991-11-30', phone: '555 0104',
    conditions: [['High cholesterol', 120]], allergies: 'none', bp: [[120, 122, 78]], pulse: [[120, 66]], ldl: [[120, 4.6], [10, 3.8]], weight: [[120, 82]], smoking: [120, 'Current smoker'],
    notes: [[120, 'First visit', 'Father had a heart attack at 52. Agreed to repeat lipids after diet changes.']] },
  { id: 'grace', name: 'Grace Lim', sex: 'female', birth: '1975-07-08', phone: '555 0105',
    conditions: [['Hypertension', 800]], allergies: [['Ibuprofen', 'Facial swelling']], meds: [['Lisinopril', '10 mg once daily', 200], ['Hydrochlorothiazide', '12.5 mg once daily', 200]],
    bp: [[200, 150, 92], [100, 140, 86], [30, 134, 84]], pulse: [[30, 72]], egfr: [[30, 84]], weight: [[30, 63]], smoking: [200, 'Never smoker'], goal: [130, 80],
    notes: [[30, 'Blood pressure check', 'States that lisinopril was raised to 20 mg by another clinic in November. No paperwork available.']] },
  { id: 'daniel', name: 'Daniel Osei', sex: 'male', birth: '1964-03-17', phone: '555 0106',
    conditions: [['COPD', 1300]], allergies: [['Sulfa drugs', 'Hives']], meds: [['Tiotropium inhaler', '18 mcg once daily', 500]],
    bp: [[150, 130, 80], [45, 132, 82]], pulse: [[45, 88]], weight: [[300, 78], [150, 75.5], [45, 72]], smoking: [150, 'Current smoker'],
    notes: [[45, 'Breathing review', 'More short of breath on hills. Using the inhaler most days, misses about 2 doses a week.']] },
  { id: 'hana', name: 'Hana Sato', sex: 'female', birth: '1997-01-25', phone: '555 0107',
    conditions: [['Asthma', 2000]], allergies: [['Peanut', 'Wheezing']], meds: [['Salbutamol inhaler', '100 mcg as needed', 400], ['Budesonide inhaler', '200 mcg twice daily', 400, 'stopped']],
    bp: [[80, 112, 70]], pulse: [[80, 76]], weight: [[80, 55]], smoking: [80, 'Never smoker'],
    notes: [[80, 'Asthma review', 'Night cough about once a week. Stopped budesonide in September because it ran out.']] },
  { id: 'peter', name: 'Peter Novak', sex: 'male', birth: '1953-12-02', phone: '555 0108', bp: [[15, 148, 86]] },
];

const doctorRef = { reference: `Practitioner/${DOCTOR_ID}`, display: 'Dr. Mai Tran' };

/** `patients` can be replaced by the evaluation. Appointments and tasks belong to the built-in patients only. */
export function buildSeed(now = new Date(), patients = people): Resource[] {
  const out: Resource[] = [];
  const at = (daysAgo: number, h = 9, m = 0) => { const d = addDays(now, -daysAgo); d.setHours(h, m, 0, 0); return d.toISOString(); };
  out.push({ resourceType: 'Practitioner', id: DOCTOR_ID, name: [{ prefix: ['Dr.'], given: ['Mai'], family: 'Tran' }] } satisfies Practitioner);

  for (const p of patients) {
    const subject = { reference: `Patient/${p.id}`, display: p.name };
    const [given, family] = p.name.split(' ');
    out.push({ resourceType: 'Patient', id: p.id, active: true, name: [{ given: [given], family }], gender: p.sex, birthDate: p.birth, telecom: [{ system: 'phone', value: p.phone }] } satisfies Patient);
    p.conditions?.forEach(([text, d], i) => out.push({ resourceType: 'Condition', id: `${p.id}-cond-${i + 1}`, subject, code: { text }, clinicalStatus: { coding: [{ code: 'active' }] }, recordedDate: at(d) } satisfies Condition));
    if (p.allergies === 'none') out.push({ resourceType: 'AllergyIntolerance', id: `${p.id}-alg-0`, patient: subject, code: { text: 'No known allergies' }, recordedDate: at(200) } satisfies AllergyIntolerance);
    else p.allergies?.forEach(([text, reaction], i) => out.push({ resourceType: 'AllergyIntolerance', id: `${p.id}-alg-${i + 1}`, patient: subject, code: { text }, reaction: [{ manifestation: [{ text: reaction }] }], recordedDate: at(200) } satisfies AllergyIntolerance));
    p.meds?.forEach(([text, dose, d, status = 'active'], i) => out.push({ resourceType: 'MedicationRequest', id: `${p.id}-med-${i + 1}`, subject, status, intent: 'plan', medicationCodeableConcept: { text }, dosageInstruction: [{ text: dose }], authoredOn: at(d) } satisfies MedicationRequest));

    const obs = (key: string, code: string, text: string, unit: string, values: [number, number][] | undefined, range?: { low?: number; high?: number }, lab = false) =>
      values?.forEach(([d, value], i) => out.push({ resourceType: 'Observation', id: `${p.id}-${key}-${i + 1}`, status: 'final', subject, effectiveDateTime: at(d), code: { text, coding: [{ system: LOINC, code }] },
        category: [{ coding: [{ code: lab ? 'laboratory' : 'vital-signs' }] }], valueQuantity: { value, unit },
        referenceRange: range ? [{ low: range.low === undefined ? undefined : { value: range.low, unit }, high: range.high === undefined ? undefined : { value: range.high, unit } }] : undefined } satisfies Observation));
    p.bp?.forEach(([d, s, di], i) => out.push(bpObservation(`${p.id}-bp-${i + 1}`, subject, at(d), s, di)));
    obs('pulse', CODES.pulse, 'Heart rate', 'bpm', p.pulse, { low: 60, high: 100 });
    obs('a1c', CODES.a1c, 'HbA1c', '%', p.a1c, { low: 4, high: 5.6 }, true);
    obs('egfr', CODES.egfr, 'Kidney function (eGFR)', 'mL/min', p.egfr, { low: 60 }, true);
    obs('ldl', CODES.ldl, 'LDL cholesterol', 'mmol/L', p.ldl, { high: 3 }, true);
    obs('weight', CODES.weight, 'Weight', 'kg', p.weight);
    if (p.smoking) out.push({ resourceType: 'Observation', id: `${p.id}-smoking`, status: 'final', subject, effectiveDateTime: at(p.smoking[0]), code: { text: 'Smoking status', coding: [{ system: LOINC, code: CODES.smoking }] }, category: [{ coding: [{ code: 'social-history' }] }], valueCodeableConcept: { text: p.smoking[1] } } satisfies Observation);
    if (p.goal) out.push({ resourceType: 'Goal', id: `${p.id}-goal-bp`, subject, lifecycleStatus: 'active', description: { text: 'Blood pressure goal' }, target: [
      { measure: { coding: [{ system: LOINC, code: CODES.systolic }] }, detailQuantity: { value: p.goal[0], unit: 'mmHg' } }, { measure: { coding: [{ system: LOINC, code: CODES.diastolic }] }, detailQuantity: { value: p.goal[1], unit: 'mmHg' } }] } satisfies Goal);
    p.notes?.forEach(([d, title, text], i) => {
      const encounter = `${p.id}-enc-${i + 1}`;
      out.push({ resourceType: 'Encounter', id: encounter, status: 'finished', class: { code: 'AMB' }, subject, reasonCode: [{ text: title }], period: { start: at(d), end: at(d, 9, 20) }, participant: [{ individual: doctorRef }] } satisfies Encounter);
      out.push({ resourceType: 'QuestionnaireResponse', id: `${p.id}-note-${i + 1}`, status: 'completed', subject, encounter: { reference: `Encounter/${encounter}` }, authored: at(d, 9, 20), author: doctorRef, item: [{ linkId: 'subjective', text: 'Subjective', answer: [{ valueString: text }] }] } satisfies QuestionnaireResponse);
    });
    p.messages?.forEach(([d, text], i) => out.push({ resourceType: 'Communication', id: `${p.id}-msg-${i + 1}`, status: 'completed', subject, sender: subject, sent: at(d, 18), payload: [{ contentString: text }] } satisfies Communication));
  }

  if (patients !== people) return out;

  // Today's list is placed around the current time, inside clinic hours.
  const base = new Date(now); base.setMinutes(now.getMinutes() < 30 ? 0 : 30, 0, 0);
  if (base.getHours() < 9) base.setHours(9, 0); if (base.getHours() >= 15) base.setHours(15, 0);
  const slot = (n: number) => new Date(+base + n * 30 * 60000);
  const appt = (id: string, person: string, start: Date, reason: string, status: Appointment['status'], arrivedMinutes?: number, priority?: number) => {
    const who = people.find((x) => x.id === person)!;
    const patient = { reference: `Patient/${person}`, display: who.name };
    out.push({ resourceType: 'Appointment', id, status, start: start.toISOString(), end: new Date(+start + 30 * 60000).toISOString(), description: reason, priority,
      participant: [{ actor: patient, status: 'accepted' }, { actor: doctorRef, status: 'accepted' }] } satisfies Appointment);
    if (arrivedMinutes !== undefined || status === 'fulfilled') {
      const arrived = new Date(+now - (arrivedMinutes ?? 90) * 60000).toISOString();
      out.push({ resourceType: 'Encounter', id: `${id}-enc`, status: status === 'fulfilled' ? 'finished' : 'arrived', class: { code: 'AMB' }, subject: patient, reasonCode: [{ text: reason }], appointment: [{ reference: `Appointment/${id}` }], participant: [{ individual: doctorRef }],
        statusHistory: [{ status: 'arrived', period: { start: arrived } }], period: status === 'fulfilled' ? { start: start.toISOString(), end: new Date(+start + 20 * 60000).toISOString() } : undefined } satisfies Encounter);
    }
  };
  appt('today-1', 'tomas', slot(-2), 'Lab results', 'fulfilled');
  appt('today-2', 'peter', slot(-1), 'New patient visit', 'noshow');
  appt('today-3', 'linh', slot(0), 'Hypertension follow-up', 'arrived', 12);
  appt('today-4', 'aisha', slot(1), 'Chest discomfort', 'arrived', 26, 1);
  appt('today-5', 'marcus', slot(2), 'Diabetes review', 'booked');
  appt('today-6', 'grace', slot(3), 'Medication review', 'booked');
  const day = (n: number, h: number, m = 0) => { const d = addDays(now, n); d.setHours(h, m, 0, 0); return d; };
  appt('next-1', 'hana', day(1, 9), 'Asthma review', 'booked');
  appt('next-2', 'daniel', day(1, 10, 30), 'Breathing review', 'booked');
  appt('next-3', 'peter', day(2, 14), 'New patient visit', 'booked');
  appt('next-4', 'tomas', day(3, 11), 'Lipid follow-up', 'booked');
  appt('next-5', 'marcus', day(-1, 10), 'Foot check', 'cancelled');

  const task = (id: string, person: string, text: string, due: number) => out.push({ resourceType: 'Task', id, status: 'requested', intent: 'order', description: text, for: { reference: `Patient/${person}`, display: people.find((x) => x.id === person)!.name }, owner: doctorRef, authoredOn: at(10), restriction: { period: { end: isoDay(addDays(now, due)) } } } satisfies Task);
  task('task-1', 'daniel', 'Call about missed inhaler doses', -2);
  task('task-2', 'linh', 'Ask about dizziness reported by message', 0);
  task('task-3', 'grace', 'Request records from the other clinic', 1);
  task('task-4', 'hana', 'Check whether the inhaler was refilled', 4);
  return out;
}

export function bpObservation(id: string | undefined, subject: Observation['subject'], when: string, sys: number, dia: number): Observation {
  const part = (code: string, text: string, value: number) => ({ code: { text, coding: [{ system: LOINC, code }] }, valueQuantity: { value, unit: 'mmHg' } });
  return { resourceType: 'Observation', id, status: 'final', subject, effectiveDateTime: when, code: { text: 'Blood pressure', coding: [{ system: LOINC, code: CODES.bp }] }, category: [{ coding: [{ code: 'vital-signs' }] }],
    component: [part(CODES.systolic, 'Systolic', sys), part(CODES.diastolic, 'Diastolic', dia)] };
}
