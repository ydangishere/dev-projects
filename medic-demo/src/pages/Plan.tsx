import { Button, Checkbox, Progress, Select, Textarea, TextInput } from '@mantine/core';
import { createReference } from '@medplum/core';
import type { CarePlan } from '@medplum/fhirtypes';
import { type FormEvent, useState } from 'react';
import { Link, useParams } from 'react-router';
import { CheckList, ClinicalAlert, Panel, StatusBadge } from '../components/ui';
import { allergyMatch, bpText, nameOf, type Of, series } from '../data/chart';
import { addDays, fmtDate, fmtDay, fmtTime, isoDay, toDate } from '../data/dates';
import { CODES } from '../data/seed';
import { useStore } from '../data/store';
import { updateEncounterStatus } from '../medplum/encounter';
import { useVisitRecords } from './Consultation';
import { MedicationTable } from './Patients';
import { BookingModal, Missing, PageHead, VisitSteps } from './shared';

const submit = (f: () => unknown) => (e: FormEvent) => { e.preventDefault(); void f(); };

export function PlanPage() {
  const { id = '' } = useParams();
  const { encounter, chart } = useVisitRecords(id);
  if (!encounter || !chart.patient) return <Missing what="Visit" />;
  return <Plan key={id} encounter={encounter} />;
}

function Plan({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run } = useStore();
  const { chart, note, impression, appointmentId } = useVisitRecords(encounter.id);
  const [booking, setBooking] = useState(false);
  const patient = chart.patient!, finished = encounter.status === 'finished', signed = note?.status === 'completed';
  const next = chart.appointments.find((a) => a.status === 'booked' && toDate(a.start) > new Date());
  const visitTasks = chart.tasks.filter((t) => t.encounter?.reference === `Encounter/${encounter.id}`);
  const decisions = chart.plan?.activity ?? [];
  const complete = () => run((m) => updateEncounterStatus(m, encounter.id, appointmentId, 'finished'), 'Visit completed');

  return (
    <>
      <VisitSteps at={finished ? 3 : 2} />
      <PageHead title={finished ? 'Visit complete' : 'Treatment and follow-up'} sub={<><Link to={`/patients/${patient.id}`}>{nameOf(patient)}</Link>, {encounter.reasonCode?.[0]?.text}</>}>
        <Button variant="default" component={Link} to={`/visits/${encounter.id}`}>{finished ? 'View note' : 'Back to consultation'}</Button>
        {finished ? <Button component={Link} to="/">Back to dashboard</Button> : <Button disabled={!signed} onClick={() => void complete()}>Complete visit</Button>}
      </PageHead>
      <div className="pg-stack">
        {finished ? <section className="pg-done" aria-label="What was saved"><h2>Saved to the record</h2><CheckList items={[
          'Signed clinical note', impression ? `${impression.finding?.length ?? 0} AI-drafted findings, each reviewed by the clinician` : 'No AI summary was used',
          `${decisions.length} treatment ${decisions.length === 1 ? 'decision' : 'decisions'} in the plan`, `${visitTasks.length} follow-up ${visitTasks.length === 1 ? 'task' : 'tasks'} created`, next ? `Next appointment ${fmtDate(next.start)}, ${fmtTime(next.start)}` : 'No follow-up appointment booked']} /></section>
          : !signed && <ClinicalAlert tone="warning" title="The note is not signed" action={<Button size="xs" variant="default" component={Link} to={`/visits/${encounter.id}`}>Open note</Button>}>Sign it to complete this visit.</ClinicalAlert>}
        <div className="pg-two">
          <div className="pg-stack"><Decisions encounter={encounter} /><Medications encounter={encounter} /></div>
          <div className="pg-stack">
            <Panel title="Next appointment">{next ? <p><strong>{fmtDate(next.start)}, {fmtTime(next.start)}</strong><br />{next.description}</p> : <p>Nothing is booked.</p>}<Button mt="sm" variant="default" onClick={() => setBooking(true)}>{next ? 'Book another' : 'Book follow-up'}</Button></Panel>
            <Tasks encounter={encounter} /><ProgressPanel encounter={encounter} /><Feedback encounter={encounter} />
          </div>
        </div>
      </div>
      <BookingModal opened={booking} onClose={() => setBooking(false)} patientId={patient.id} reason={`${encounter.reasonCode?.[0]?.text?.replace(/ follow-up$/, '') ?? 'Visit'} follow-up`} day={isoDay(addDays(new Date(), 28))} />
    </>
  );
}

function Decisions({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run, doctor } = useStore();
  const { chart } = useVisitRecords(encounter.id);
  const [type, setType] = useState<string | null>('Monitoring'), [text, setText] = useState('');
  const plan = chart.plan, list = plan?.activity ?? [];
  const add = async () => {
    const description = text.trim(); if (!description) return;
    const activity: NonNullable<CarePlan['activity']>[number] = { detail: { status: 'in-progress', code: { text: type ?? 'Other' }, description, performer: [createReference(doctor)], scheduledString: new Date().toISOString() } };
    const ok = await run((m) => plan ? m.updateResource({ ...plan, activity: [...list, activity] }) : m.createResource<CarePlan>({ resourceType: 'CarePlan', status: 'active', intent: 'plan', subject: createReference(chart.patient!), encounter: createReference(encounter), author: createReference(doctor), created: new Date().toISOString(), activity: [activity] }), 'Decision recorded');
    if (ok) setText('');
  };
  const toggle = (i: number) => plan && run((m) => m.updateResource({ ...plan, activity: list.map((a, j) => (j === i ? { ...a, detail: { ...a.detail!, status: a.detail?.status === 'completed' ? 'in-progress' : 'completed' } } : a)) }));
  return <Panel title="Treatment decisions" meta={<span className="cc-caption">Entered by the clinician, never by AI</span>}>
    {list.length > 0 && <ul className="pg-tasks">{list.map((a, i) => <li key={i}><Checkbox aria-label={`Done: ${a.detail?.description}`} checked={a.detail?.status === 'completed'} onChange={() => void toggle(i)} /><div><span>{a.detail?.description}</span><span className="cc-caption">{a.detail?.code?.text}, {fmtDate(a.detail?.scheduledString)}</span></div><StatusBadge tone={a.detail?.status === 'completed' ? 'success' : 'info'}>{a.detail?.status === 'completed' ? 'Done' : 'In progress'}</StatusBadge></li>)}</ul>}
    {encounter.status !== 'finished' && <form className="pg-form pg-inline" onSubmit={submit(add)}><Select label="Type" data={['Medication', 'Monitoring', 'Lifestyle', 'Referral', 'Other']} value={type} onChange={setType} allowDeselect={false} w={150} /><TextInput label="Decision" value={text} onChange={(e) => setText(e.currentTarget.value)} /><Button type="submit" variant="default" disabled={!text.trim()}>Add decision</Button></form>}
  </Panel>;
}

function Medications({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run, doctor } = useStore();
  const { chart } = useVisitRecords(encounter.id);
  const [name, setName] = useState(''), [dose, setDose] = useState(''), [ack, setAck] = useState(false);
  const allergy = allergyMatch(chart, name);
  const duplicate = name.trim().length > 2 && chart.medications.find((m) => m.status === 'active' && m.medicationCodeableConcept?.text?.toLowerCase() === name.trim().toLowerCase());
  const ready = name.trim() && dose.trim() && (!allergy || ack);
  const add = async () => {
    if (!ready) return;
    const ok = await run((m) => m.createResource({ resourceType: 'MedicationRequest', status: 'active', intent: 'plan', subject: createReference(chart.patient!), encounter: createReference(encounter), requester: createReference(doctor), authoredOn: new Date().toISOString(), medicationCodeableConcept: { text: name.trim() }, dosageInstruction: [{ text: dose.trim() }], note: allergy ? [{ text: `Clinician reviewed the recorded allergy: ${allergy}` }] : undefined }), 'Medication record added');
    if (ok) { setName(''); setDose(''); setAck(false); }
  };
  return <Panel title="Medication records" meta={<span className="cc-caption">Records only. Nothing is sent to a pharmacy</span>}>
    <MedicationTable chart={chart} action={encounter.status === 'finished' ? undefined : (med) => med.status === 'active' && <Button size="xs" variant="subtle" aria-label={`Mark ${med.medicationCodeableConcept?.text} as stopped`} onClick={() => void run((m) => m.patchResource('MedicationRequest', med.id, [{ op: 'replace', path: '/status', value: 'stopped' }]), 'Marked as stopped')}>Mark stopped</Button>} />
    {encounter.status !== 'finished' && <form className="pg-form pg-inline" onSubmit={submit(add)}><TextInput label="Medication" value={name} onChange={(e) => { setName(e.currentTarget.value); setAck(false); }} /><TextInput label="Dose and frequency" value={dose} onChange={(e) => setDose(e.currentTarget.value)} /><Button type="submit" variant="default" disabled={!ready}>Add record</Button></form>}
    <div className="pg-stack pg-top">
      {!chart.allergies.length && name.trim() && <ClinicalAlert tone="warning" title="Allergy status is not recorded">This entry cannot be checked against allergies.</ClinicalAlert>}
      {allergy && <ClinicalAlert tone="critical" title={`Recorded allergy: ${allergy}`}><Checkbox mt={6} label="I have reviewed this allergy" checked={ack} onChange={(e) => setAck(e.currentTarget.checked)} /></ClinicalAlert>}
      {duplicate && <ClinicalAlert tone="warning" title={`${duplicate.medicationCodeableConcept?.text} is already active`}>Recorded as {duplicate.dosageInstruction?.[0]?.text}.</ClinicalAlert>}
    </div>
  </Panel>;
}

function Tasks({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run, doctor } = useStore();
  const { chart } = useVisitRecords(encounter.id);
  const today = isoDay(new Date());
  const [text, setText] = useState(''), [due, setDue] = useState(isoDay(addDays(new Date(), 7)));
  const add = async () => {
    if (!text.trim() || !due) return;
    const ok = await run((m) => m.createResource({ resourceType: 'Task', status: 'requested', intent: 'order', description: text.trim(), for: { ...createReference(chart.patient!), display: nameOf(chart.patient) }, encounter: createReference(encounter), owner: createReference(doctor), requester: createReference(doctor), authoredOn: new Date().toISOString(), restriction: { period: { end: due } } }), 'Task created');
    if (ok) setText('');
  };
  return <Panel title="Follow-up tasks">
    {chart.tasks.length > 0 && <ul className="pg-tasks">{chart.tasks.map((t) => { const done = t.status === 'completed', d = t.restriction?.period?.end ?? ''; return <li key={t.id}><Checkbox aria-label={`Complete: ${t.description}`} checked={done} onChange={() => void run((m) => m.patchResource('Task', t.id, [{ op: 'replace', path: '/status', value: done ? 'requested' : 'completed' }]))} /><div><span>{t.description}</span><span className="cc-caption">Due {fmtDay(d)}</span></div>{done ? <StatusBadge tone="success">Done</StatusBadge> : d < today && <StatusBadge tone="critical">Overdue</StatusBadge>}</li>; })}</ul>}
    <form className="pg-form" onSubmit={submit(add)}><TextInput label="New task" value={text} onChange={(e) => setText(e.currentTarget.value)} /><TextInput label="Due date" type="date" min={today} value={due} onChange={(e) => setDue(e.currentTarget.value)} /><Button type="submit" variant="default" disabled={!text.trim() || !due}>Create task</Button></form>
  </Panel>;
}

function ProgressPanel({ encounter }: { encounter: Of<'Encounter'> }) {
  const { chart } = useVisitRecords(encounter.id);
  const acts = chart.plan?.activity ?? [];
  const total = chart.tasks.length + acts.length, done = chart.tasks.filter((t) => t.status === 'completed').length + acts.filter((a) => a.detail?.status === 'completed').length;
  const bp = series(chart, CODES.bp);
  return <Panel title="Progress">
    <p>{total ? `${done} of ${total} decisions and tasks done` : 'No decisions or tasks yet.'}</p>
    {total > 0 && <Progress mt={8} value={(done / total) * 100} color="iris.6" aria-label="Decisions and tasks done" />}
    {bp.length > 1 && <p className="pg-top">Blood pressure: {bpText(bp[0])} on {fmtDate(bp[0].effectiveDateTime)}, {bpText(bp.at(-1)!)} on {fmtDate(bp.at(-1)!.effectiveDateTime)}.</p>}
  </Panel>;
}

function Feedback({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run } = useStore();
  const { chart } = useVisitRecords(encounter.id);
  const [text, setText] = useState('');
  const add = async () => {
    if (!text.trim()) return;
    const who = createReference(chart.patient!);
    if (await run((m) => m.createResource({ resourceType: 'Communication', status: 'completed', subject: who, sender: who, encounter: createReference(encounter), sent: new Date().toISOString(), payload: [{ contentString: text.trim() }] }), 'Feedback recorded')) setText('');
  };
  return <Panel title="Patient feedback">
    {chart.messages.length ? <ul className="pg-quotes">{[...chart.messages].reverse().map((m) => <li key={m.id}><p>{m.payload?.[0]?.contentString}</p><span className="cc-caption">{fmtDate(m.sent)}</span></li>)}</ul> : <p>No feedback yet.</p>}
    <form className="pg-form pg-top" onSubmit={submit(add)}><Textarea label="Add what the patient said" autosize minRows={2} value={text} onChange={(e) => setText(e.currentTarget.value)} /><Button type="submit" variant="default" disabled={!text.trim()}>Save feedback</Button></form>
  </Panel>;
}
