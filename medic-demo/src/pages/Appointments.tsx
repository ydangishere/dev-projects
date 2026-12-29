import { ActionIcon, Button, SegmentedControl, Select } from '@mantine/core';
import { IconCalendarPlus, IconChevronLeft, IconChevronRight } from '@tabler/icons-react';
import { useState } from 'react';
import { useSearchParams } from 'react-router';
import { type Column, DataTable, Panel, StateMessage } from '../components/ui';
import { apptStatus, describe, nameOf, type Of, patientIdOf } from '../data/chart';
import { addDays, fmtDate, fmtDay, fmtTime, isoDay, startOfWeek, toDate, weekday } from '../data/dates';
import { useStore } from '../data/store';
import { ApptStatus, BookingModal, HOURS, PageHead, PatientLink, useVisit } from './shared';

const VIEW = 'care-concept-calendar-view';
export function AppointmentsPage() {
  const { records } = useStore();
  const visit = useVisit();
  const [params, setParams] = useSearchParams();
  const status = params.get('status');
  const [view, setViewState] = useState(status ? 'list' : (localStorage.getItem(VIEW) ?? 'week'));
  const setView = (v: string) => { setViewState(v); localStorage.setItem(VIEW, v); };
  const [week, setWeek] = useState(() => startOfWeek(new Date()));
  const [picked, setPicked] = useState<string | null>(null);
  const [booking, setBooking] = useState<{ move?: Of<'Appointment'>; day?: string } | null>(null);
  const days = Array.from({ length: 7 }, (_, i) => addDays(week, i));
  const inWeek = records.Appointment.filter((a) => toDate(a.start) >= week && toDate(a.start) < addDays(week, 7) && (!status || a.status === status)).sort((a, b) => a.start!.localeCompare(b.start!));
  const person = (a: Of<'Appointment'>) => records.Patient.find((p) => p.id === patientIdOf(a));
  const sel = records.Appointment.find((a) => a.id === picked);
  const today = isoDay(new Date());

  const columns: Column<Of<'Appointment'>>[] = [
    { key: 'when', header: 'Date and time', sort: (a) => a.start!, cell: (a) => <span className="pg-num">{fmtDay(a.start)}, {fmtTime(a.start)}</span> },
    { key: 'patient', header: 'Patient', sort: (a) => nameOf(person(a)), cell: (a) => <PatientLink id={patientIdOf(a)} name={nameOf(person(a))} /> },
    { key: 'reason', header: 'Reason', cell: (a) => a.description },
    { key: 'status', header: 'Status', cell: (a) => <ApptStatus a={a} /> },
    { key: 'open', header: 'Details', cell: (a) => <Button size="xs" variant="default" aria-label={`Details for ${nameOf(person(a))}, ${fmtDay(a.start)}`} onClick={() => setPicked(a.id)}>Details</Button> },
  ];

  return (
    <>
      <PageHead title="Appointments" sub={`${fmtDay(week)} to ${fmtDate(addDays(week, 6))}`}><Button leftSection={<IconCalendarPlus size={18} />} onClick={() => setBooking({})}>Book appointment</Button></PageHead>
      <div className="pg-toolbar">
        <div className="pg-row"><ActionIcon variant="default" size={36} radius="xl" aria-label="Previous week" onClick={() => setWeek(addDays(week, -7))}><IconChevronLeft size={18} /></ActionIcon>
          <Button variant="default" onClick={() => setWeek(startOfWeek(new Date()))}>This week</Button>
          <ActionIcon variant="default" size={36} radius="xl" aria-label="Next week" onClick={() => setWeek(addDays(week, 7))}><IconChevronRight size={18} /></ActionIcon></div>
        <Select aria-label="Status" placeholder="All statuses" clearable clearButtonProps={{ 'aria-label': 'Clear status' }} w={190} value={status} onChange={(v) => setParams(v ? { status: v } : {})} data={Object.entries(apptStatus).map(([value, s]) => ({ value, label: s!.label }))} />
        <SegmentedControl value={view} onChange={setView} data={[{ value: 'week', label: 'Week' }, { value: 'list', label: 'List' }]} aria-label="Appointment view" />
      </div>
      <div className="pg-cal-layout">
        {view === 'week' ? (
          <div className="pg-cal-wrap" tabIndex={0} role="region" aria-label="Week calendar"><div className="pg-cal">
            <div className="pg-cal-hours" aria-hidden>{Array.from({ length: HOURS.CLOSE - HOURS.OPEN }, (_, i) => <span key={i} style={{ top: 44 + i * 64 }}>{String(HOURS.OPEN + i).padStart(2, '0')}:00</span>)}</div>
            {days.map((d) => (
              <section key={+d} data-today={isoDay(d) === today || undefined} aria-label={`${weekday(d)} ${fmtDay(d)}`}>
                <h3>{weekday(d).slice(0, 3)} <span>{d.getDate()}</span></h3>
                {/* Cancelled and missed slots can be rebooked, so they show in the list and not here unless filtered for. */}
                {inWeek.filter((a) => isoDay(a.start) === isoDay(d) && (status || !['cancelled', 'noshow'].includes(a.status))).map((a) => (
                  <button type="button" key={a.id} className="pg-event" aria-label={`${nameOf(person(a))}, ${fmtTime(a.start)}, ${a.description}, ${apptStatus[a.status]?.label}`} data-tone={apptStatus[a.status]?.tone} aria-pressed={picked === a.id} onClick={() => setPicked(a.id)}
                    style={{ top: 44 + ((toDate(a.start).getHours() - HOURS.OPEN) * 60 + toDate(a.start).getMinutes()) * (64 / 60), height: Math.max(30, (+toDate(a.end) - +toDate(a.start)) / 60000 * (64 / 60) - 2) }}>
                    <strong>{nameOf(person(a))}</strong>
                  </button>))}
              </section>))}
          </div></div>
        ) : <Panel>{inWeek.length ? <DataTable caption="Appointments this week" columns={columns} rows={inWeek} rowKey={(a) => a.id} />
          : <StateMessage tone="neutral" title="No appointments match" action={status ? 'Clear status' : undefined} onAction={() => setParams({})}>Try another week or status.</StateMessage>}</Panel>}
        <aside aria-label="Appointment details"><Panel title="Details">
          {sel ? <div className="pg-detail">
            <div><PatientLink id={patientIdOf(sel)} name={nameOf(person(sel))} /><span className="cc-caption">{person(sel) && describe(person(sel)!)}</span></div>
            <dl><dt className="cc-label">When</dt><dd>{weekday(sel.start)}, {fmtDate(sel.start)}, {fmtTime(sel.start)} to {fmtTime(sel.end)}</dd><dt className="cc-label">Reason</dt><dd>{sel.description}</dd><dt className="cc-label">Status</dt><dd><ApptStatus a={sel} /></dd></dl>
            {sel.status === 'booked' && isoDay(sel.start) === today && <Button onClick={() => visit.checkIn(sel)}>Check in</Button>}
            {['arrived', 'checked-in'].includes(sel.status) && <Button onClick={() => visit.start(sel)}>{sel.status === 'arrived' ? 'Start visit' : 'Continue visit'}</Button>}
            {sel.status === 'booked' && <>
              <Button variant="default" onClick={() => setBooking({ move: sel, day: isoDay(sel.start) })}>Reschedule</Button>
              {toDate(sel.start) < new Date() && <Button variant="default" onClick={() => visit.setStatus(sel, 'noshow', 'Marked as did not attend')}>Did not attend</Button>}
              <Button variant="subtle" onClick={() => visit.setStatus(sel, 'cancelled', 'Appointment cancelled')}>Cancel appointment</Button></>}
          </div> : <p className="pg-hint">Select an appointment to check in, start, move or cancel it.</p>}
        </Panel></aside>
      </div>
      <BookingModal opened={!!booking} onClose={() => setBooking(null)} move={booking?.move} day={booking?.day} />
    </>
  );
}
