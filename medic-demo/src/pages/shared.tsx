import { Button, Modal, Select, TextInput } from '@mantine/core';
import type { WithId } from '@medplum/core';
import type { Appointment } from '@medplum/fhirtypes';
import { type ReactNode, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { StateMessage, StatusBadge } from '../components/ui';
import { apptStatus, encounterFor, nameOf, patientIdOf, type Records } from '../data/chart';
import { addDays, fmtDate, fmtTime, isoDay, toDate } from '../data/dates';
import { useStore } from '../data/store';
import { createAppointment, createEncounter, updateEncounterStatus } from '../medplum/encounter';

export const PageHead = ({ title, sub, children }: { title: ReactNode; sub?: ReactNode; children?: ReactNode }) => (
  <header className="pg-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div><div className="pg-head-actions">{children}</div></header>
);
export const ApptStatus = ({ a }: { a: Appointment }) => { const s = apptStatus[a.status] ?? { label: a.status, tone: 'neutral' as const }; return <StatusBadge tone={s.tone}>{s.label}</StatusBadge>; };
export const Missing = ({ what }: { what: string }) => { const go = useNavigate(); return <StateMessage tone="neutral" title={`${what} not found`} action="Back to dashboard" onAction={() => go('/')}>The link may be from before the demo data was reset.</StateMessage>; };

export function useVisit() {
  const { run, records, doctor } = useStore();
  const go = useNavigate();
  const open = async (a: WithId<Appointment>, status: 'arrived' | 'in-progress', done?: string) => run(async (m) => {
    const e = encounterFor(records, a.id) ?? await createEncounter(m, { reference: `Patient/${patientIdOf(a)}` }, a, doctor);
    if (e.status !== status) await updateEncounterStatus(m, e.id, a.id, status);
    return e.id;
  }, done);
  return {
    checkIn: (a: WithId<Appointment>) => open(a, 'arrived', 'Patient checked in'),
    start: async (a: WithId<Appointment>) => { const id = a.status === 'checked-in' ? encounterFor(records, a.id)?.id : await open(a, 'in-progress'); if (id) go(`/visits/${id}`); },
    setStatus: (a: WithId<Appointment>, status: 'cancelled' | 'noshow' | 'booked', done: string) => run(async (m) => {
      const e = encounterFor(records, a.id);
      if (e && status !== 'booked') await updateEncounterStatus(m, e.id, undefined, 'cancelled');
      await m.patchResource('Appointment', a.id, [{ op: 'replace', path: '/status', value: status }]);
    }, done),
  };
}

const OPEN = 8, CLOSE = 17, STEP = 30;
export const HOURS = { OPEN, CLOSE };
export function freeSlots(r: Records, day: string, ignore?: string, now = new Date()) {
  const taken = r.Appointment.filter((a) => a.id !== ignore && !['cancelled', 'noshow'].includes(a.status) && isoDay(a.start) === day);
  return Array.from({ length: ((CLOSE - OPEN) * 60) / STEP }, (_, i) => {
    const start = toDate(day); start.setMinutes(OPEN * 60 + i * STEP);
    const end = new Date(+start + STEP * 60000);
    const busy = taken.some((a) => toDate(a.start) < end && toDate(a.end) > start);
    return { value: fmtTime(start), label: `${fmtTime(start)}${busy ? ', booked' : start < now ? ', past' : ''}`, disabled: busy || start < now };
  });
}

/** Books a new appointment, or moves an existing one when `move` is given. */
export function BookingModal({ opened, onClose, patientId, move, reason: initialReason = '', day: initialDay }: { opened: boolean; onClose: () => void; patientId?: string; move?: WithId<Appointment>; reason?: string; day?: string }) {
  return <Modal opened={opened} onClose={onClose} title={move ? 'Reschedule appointment' : 'Book appointment'} closeButtonProps={{ 'aria-label': 'Close' }}>
    {opened && <BookingForm {...{ onClose, patientId, move, initialReason, initialDay }} />}
  </Modal>;
}
function BookingForm({ onClose, patientId, move, initialReason, initialDay }: { onClose: () => void; patientId?: string; move?: WithId<Appointment>; initialReason: string; initialDay?: string }) {
  const { records, run, doctor } = useStore();
  const today = isoDay(new Date());
  const [who, setWho] = useState<string | null>(patientId ?? (move ? patientIdOf(move) : null));
  const [day, setDay] = useState(initialDay && initialDay >= today ? initialDay : isoDay(addDays(new Date(), 1)));
  const [time, setTime] = useState<string | null>(null);
  const [reason, setReason] = useState(move?.description ?? initialReason);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const slots = day ? freeSlots(records, day, move?.id) : [];
  const valid = who && reason.trim() && time && slots.some((s) => s.value === time && !s.disabled);
  const save = async () => {
    setTried(true); if (!valid) return;
    setBusy(true);
    const start = toDate(day); const [h, min] = time.split(':').map(Number); start.setHours(h, min);
    const end = new Date(+start + STEP * 60000);
    const ok = await run(async (m) => {
      if (move) { await m.patchResource('Appointment', move.id, [{ op: 'replace', path: '/start', value: start.toISOString() }, { op: 'replace', path: '/end', value: end.toISOString() }]); return true; }
      await createAppointment(m, start, end, records.Patient.find((p) => p.id === who)!, doctor, reason.trim()); return true;
    }, `${move ? 'Moved to' : 'Booked for'} ${fmtDate(start)}, ${time}`);
    setBusy(false); if (ok) onClose();
  };
  return (
    <form className="pg-form" noValidate onSubmit={(e) => { e.preventDefault(); void save(); }}>
      <Select label="Patient" searchable disabled={!!patientId || !!move} data={records.Patient.map((p) => ({ value: p.id, label: nameOf(p) }))} value={who} onChange={setWho} required error={tried && !who && 'Choose a patient'} nothingFoundMessage="No patient with that name" />
      <TextInput label="Reason" value={reason} disabled={!!move} onChange={(e) => setReason(e.currentTarget.value)} required error={tried && !reason.trim() && 'Enter a reason'} />
      <TextInput label="Date" type="date" min={today} value={day} onChange={(e) => { setDay(e.currentTarget.value); setTime(null); }} required error={tried && !day && 'Choose a date'} />
      <Select label="Time" data={slots} value={time} onChange={setTime} required error={tried && !time && 'Choose a time'} placeholder={slots.some((s) => !s.disabled) ? 'Free times' : 'No free times on this day'} />
      <div className="pg-row"><Button type="submit" loading={busy}>{move ? 'Move appointment' : 'Book appointment'}</Button><Button variant="subtle" onClick={onClose}>Cancel</Button></div>
    </form>
  );
}

const STEPS = ['Appointment', 'Consultation', 'Treatment and follow-up', 'Complete'];
export function VisitSteps({ at }: { at: number }) {
  return <ol className="pg-steps" aria-label="Visit progress">{STEPS.map((s, i) => <li key={s} data-state={i < at ? 'done' : i === at ? 'now' : undefined} aria-current={i === at ? 'step' : undefined}>{s}{i < at && <span className="cc-sr">, done</span>}</li>)}</ol>;
}
export const PatientLink = ({ id, name }: { id: string; name?: string }) => <Link className="pg-name" to={`/patients/${id}`}>{name}</Link>;
