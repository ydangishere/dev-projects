import type { Finding, SourceRecord } from '../components/aiReview';
import type { StatusTone } from '../design/tokens';

/** Everything here is invented for demonstration. No real patient is described. */
export const bp = [
  { date: '12 Aug', systolic: 158, diastolic: 96 }, { date: '9 Sep', systolic: 152, diastolic: 94 },
  { date: '14 Oct', systolic: 146, diastolic: 90 }, { date: '11 Nov', systolic: 149, diastolic: 91 },
  { date: '2 Dec', systolic: 142, diastolic: 88 }, { date: '22 Dec', systolic: 138, diastolic: 86 },
];
export interface Visit { time: string; patient: string; age: number; reason: string; status: string; tone: StatusTone; wait: number }
export const visits: Visit[] = [
  { time: '08:30', patient: 'Demo Patient A', age: 58, reason: 'Hypertension follow-up', status: 'In consultation', tone: 'info', wait: 0 },
  { time: '09:00', patient: 'Demo Patient B', age: 44, reason: 'Type 2 diabetes review', status: 'Checked in', tone: 'success', wait: 12 },
  { time: '09:20', patient: 'Demo Patient C', age: 67, reason: 'Chest discomfort', status: 'Needs triage', tone: 'critical', wait: 26 },
  { time: '09:40', patient: 'Demo Patient D', age: 35, reason: 'Lab results', status: 'Late', tone: 'warning', wait: 0 },
  { time: '10:00', patient: 'Demo Patient E', age: 51, reason: 'Medication review', status: 'Scheduled', tone: 'neutral', wait: 0 },
];
export const sources: SourceRecord[] = [
  { id: 'obs-bp-0812', kind: 'Observation', title: 'Blood pressure', date: '12 Aug 2026', excerpt: 'Seated, left arm: 158/96 mmHg. Pulse 80 bpm.' },
  { id: 'obs-bp-1222', kind: 'Observation', title: 'Blood pressure', date: '22 Dec 2026', excerpt: 'Seated, left arm: 138/86 mmHg. Pulse 74 bpm.' },
  { id: 'obs-a1c-1202', kind: 'Lab result', title: 'HbA1c', date: '2 Dec 2026', excerpt: 'HbA1c 7.6%. Laboratory reference range 4.0 to 5.6%.' },
  { id: 'med-metformin', kind: 'Medication record', title: 'Metformin', date: '9 Sep 2026', excerpt: 'Metformin 500 mg, twice daily. Status: active.' },
  { id: 'note-1202', kind: 'Visit note', title: 'Visit note', date: '2 Dec 2026', excerpt: 'Patient reports taking metformin once daily since October because of stomach upset.' },
];
export const findings: Finding[] = [
  { id: 'f1', text: 'Latest recorded blood pressure is 138/86 mmHg, down from 158/96 mmHg in August.', certainty: 'documented', sourceIds: ['obs-bp-1222', 'obs-bp-0812'], decision: 'pending' },
  { id: 'f2', text: 'Metformin is recorded as twice daily, but the last visit note says the patient takes it once daily.', certainty: 'conflicting', sourceIds: ['med-metformin', 'note-1202'], decision: 'pending' },
  { id: 'f3', text: 'HbA1c was 7.6% on 2 December. Only one result is on file, so no trend can be shown.', certainty: 'limited', sourceIds: ['obs-a1c-1202'], decision: 'pending' },
  { id: 'f4', text: 'Patient has a family history of heart disease.', certainty: 'documented', sourceIds: [], decision: 'pending' },
];
export const missing = ['Kidney function result in the past 12 months', 'Allergy status', 'Smoking history'];
