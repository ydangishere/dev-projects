import { Button, Checkbox } from '@mantine/core';
import { IconArmchair, IconCalendarPlus, IconSearch, IconStethoscope } from '@tabler/icons-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { QuickAction } from '../components/clinical';
import { type Column, DataTable, Panel, StateMessage, StatusBadge } from '../components/ui';
import { chartOf, describe, gaps, nameOf, type Of, patientIdOf, waitingQueue } from '../data/chart';
import { fmtDate, fmtDay, fmtTime, isoDay, minutesSince, weekday } from '../data/dates';
import { useStore } from '../data/store';
import { ApptStatus, BookingModal, PageHead, PatientLink, useVisit } from './shared';

export function useNow() {
  const [now, set] = useState(() => new Date());
  useEffect(() => { const t = setInterval(() => set(new Date()), 30_000); return () => clearInterval(t); }, []);
  return now;
}

export function DashboardPage() {
  const { records, doctor, run } = useStore();
  const visit = useVisit(), go = useNavigate(), now = useNow();
  const [booking, setBooking] = useState(false);
  const today = isoDay(now);
  const appts = records.Appointment.filter((a) => isoDay(a.start) === today && a.status !== 'cancelled').sort((a, b) => a.start!.localeCompare(b.start!));
  const queue = waitingQueue(records), next = queue[0], active = appts.find((a) => a.status === 'checked-in');
  const nextPatient = records.Patient.find((p) => p.id === (next && patientIdOf(next.appointment)));
  const nextGaps = nextPatient ? gaps(chartOf(records, nextPatient.id), now) : [];
  const tasks = records.Task.filter((t) => t.status !== 'completed').sort((a, b) => (a.restriction?.period?.end ?? '').localeCompare(b.restriction?.period?.end ?? ''));
  const due = (t: Of<'Task'>) => t.restriction?.period?.end ?? '';

  const columns: Column<Of<'Appointment'>>[] = [
    { key: 'time', header: 'Time', sort: (a) => a.start!, cell: (a) => <span className="pg-num">{fmtTime(a.start)}</span> },
    { key: 'patient', header: 'Patient', sort: (a) => nameOf(records.Patient.find((p) => p.id === patientIdOf(a))), cell: (a) => { const p = records.Patient.find((x) => x.id === patientIdOf(a)); return p && <><PatientLink id={p.id} name={nameOf(p)} /><br /><span className="cc-caption">{describe(p, now)}</span></>; } },
    { key: 'reason', header: 'Reason', cell: (a) => a.description },
    { key: 'status', header: 'Status', cell: (a) => <ApptStatus a={a} /> },
    { key: 'action', header: 'Action', cell: (a) => {
      const name = nameOf(records.Patient.find((p) => p.id === patientIdOf(a)));
      if (a.status === 'booked') return <Button size="xs" variant="default" aria-label={`Check in ${name}`} onClick={() => visit.checkIn(a)}>Check in</Button>;
      if (a.status === 'arrived') return <Button size="xs" variant="default" aria-label={`Start visit with ${name}`} onClick={() => visit.start(a)}>Start visit</Button>;
      if (a.status === 'checked-in') return <Button size="xs" variant="default" aria-label={`Continue visit with ${name}`} onClick={() => visit.start(a)}>Continue</Button>;
      return null;
    } },
  ];

  return (
    <>
      <PageHead title={<>Good {now.getHours() < 12 ? 'morning' : now.getHours() < 18 ? 'afternoon' : 'evening'}, <span className="cc-em">{nameOf(doctor)}</span></>}
        sub={`${weekday(now)}, ${fmtDate(now)}. ${appts.length} appointments, ${queue.length} waiting, ${tasks.filter((t) => due(t) <= today).length} tasks due.`} />
      <div className="pg-dash">
        <section className="pg-next" aria-label="Next patient">
          {active ? <>
            <span className="cc-label">Visit in progress</span><h2>{nameOf(records.Patient.find((p) => p.id === patientIdOf(active)))}</h2><p>{active.description}</p>
            <Button color="white" c="ink.9" onClick={() => visit.start(active)}>Continue visit</Button>
          </> : next && nextPatient ? <>
            <span className="cc-label">Next patient{next.appointment.priority === 1 ? ', urgent' : ''}</span>
            <h2>{nameOf(nextPatient)}</h2>
            <p>{next.appointment.description}. {describe(nextPatient, now)}. Waiting {minutesSince(next.since, now)} min.</p>
            {nextGaps.length > 0 && <p className="cc-caption">Not in the record: {nextGaps.join(', ').toLowerCase().replace('hba1c', 'HbA1c')}</p>}
            <div className="pg-row"><Button color="white" c="ink.9" onClick={() => visit.start(next.appointment)}>Start visit</Button><Button variant="outline" color="white" component={Link} to={`/patients/${nextPatient.id}`}>View record</Button></div>
          </> : <><span className="cc-label">Waiting room</span><h2>Nobody is waiting</h2><p>Patients appear here after check-in.</p></>}
        </section>
        <Panel title="Waiting queue" meta={<span className="cc-caption">Urgent first, then longest wait</span>}>
          {queue.length ? <ol className="pg-queue">{queue.map(({ appointment: a, since }) => { const p = records.Patient.find((x) => x.id === patientIdOf(a)); return (
            <li key={a.id}><div><PatientLink id={patientIdOf(a)} name={nameOf(p)} /><span className="cc-caption">{a.description}</span></div>{a.priority === 1 && <StatusBadge tone="critical">Urgent</StatusBadge>}<span className="pg-num">{minutesSince(since, now)} min</span></li>); })}</ol>
            : <StateMessage tone="neutral" title="The waiting room is empty">Check in a patient to start the queue.</StateMessage>}
        </Panel>
        <Panel title="Quick actions"><div className="cc-actions">
          <QuickAction icon={IconArmchair} label="Waiting room" count={queue.length} onClick={() => go('/appointments?status=arrived')} />
          <QuickAction icon={IconStethoscope} label={active ? 'Open visit' : 'Next visit'} onClick={() => { const a = active ?? next?.appointment; if (a) void visit.start(a); else go('/appointments'); }} />
          <QuickAction icon={IconSearch} label="Find patient" onClick={() => go('/patients')} />
          <QuickAction icon={IconCalendarPlus} label="Book" onClick={() => setBooking(true)} />
        </div></Panel>
        <div className="pg-wide"><Panel title="Today’s appointments" meta={<Link to="/appointments">Open calendar</Link>}>
          {appts.length ? <DataTable caption="Today’s appointments" columns={columns} rows={appts} rowKey={(a) => a.id} /> : <StateMessage tone="neutral" title="No appointments today" action="Book appointment" onAction={() => setBooking(true)}>New bookings will appear here.</StateMessage>}
        </Panel></div>
        <Panel title="Follow-up tasks" meta={<span className="cc-caption">{tasks.length} open</span>}>
          {tasks.length ? <ul className="pg-tasks">{tasks.map((t) => (
            <li key={t.id}><Checkbox aria-label={`Complete: ${t.description}`} checked={false} onChange={() => run((m) => m.patchResource('Task', t.id, [{ op: 'replace', path: '/status', value: 'completed' }]), 'Task completed')} />
              <div><span>{t.description}</span><PatientLink id={t.for?.reference?.slice(8) ?? ''} name={t.for?.display} /></div>
              {due(t) < today ? <StatusBadge tone="critical">Overdue, {fmtDay(due(t))}</StatusBadge> : due(t) === today ? <StatusBadge tone="warning">Due today</StatusBadge> : <span className="cc-caption">{fmtDay(due(t))}</span>}</li>))}</ul>
            : <StateMessage tone="success" title="All tasks are done">Tasks from treatment plans appear here.</StateMessage>}
        </Panel>
      </div>
      <BookingModal opened={booking} onClose={() => setBooking(false)} />
    </>
  );
}
