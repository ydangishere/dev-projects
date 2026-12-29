import { Button, SegmentedControl, TextInput } from '@mantine/core';
import { IconCalendarPlus, IconSearch } from '@tabler/icons-react';
import { useState } from 'react';
import { useParams } from 'react-router';
import { TrendChart, type TrendPoint, type TrendSeries } from '../components/TrendChart';
import { ClinicalAlert, type Column, DataTable, Metric, Panel, StateMessage, StatusBadge } from '../components/ui';
import { apptStatus, bpGoal, bpText, chartOf, type Chart, codeOf, describe, gaps, latest, nameOf, type Of, part, rangeText, series, standing, noteText, valueText } from '../data/chart';
import { fmtDate, fmtDay, fmtTime, isoDay, toDate } from '../data/dates';
import { CODES } from '../data/seed';
import { useStore } from '../data/store';
import { BookingModal, Missing, PageHead, PatientLink, useVisit } from './shared';

export function PatientsPage() {
  const { records } = useStore();
  const [q, setQ] = useState('');
  const upcoming = (id: string) => chartOf(records, id).appointments.find((a) => a.status === 'booked' && toDate(a.start) > new Date());
  const rows = records.Patient.filter((p) => (nameOf(p) + chartOf(records, p.id).conditions.map((c) => c.code?.text).join(' ')).toLowerCase().includes(q.trim().toLowerCase()));
  const columns: Column<Of<'Patient'>>[] = [
    { key: 'name', header: 'Patient', sort: nameOf, cell: (p) => <><PatientLink id={p.id} name={nameOf(p)} /><br /><span className="cc-caption">{describe(p)}</span></> },
    { key: 'cond', header: 'Conditions', cell: (p) => chartOf(records, p.id).conditions.map((c) => c.code?.text).join(', ') || 'None recorded' },
    { key: 'last', header: 'Last visit', cell: (p) => { const e = chartOf(records, p.id).encounters.filter((x) => x.status === 'finished').at(-1); return e ? fmtDate(e.period?.start) : 'No visits'; } },
    { key: 'next', header: 'Next appointment', cell: (p) => { const a = upcoming(p.id); return a ? `${fmtDate(a.start)}, ${fmtTime(a.start)}` : 'None'; } },
  ];
  return <>
    <PageHead title="Patients" sub="Search by name or condition." />
    <Panel><div className="cc-filters" style={{ marginBottom: 12 }}><TextInput label="Search" placeholder="Name or condition" leftSection={<IconSearch size={16} />} value={q} onChange={(e) => setQ(e.currentTarget.value)} w={300} /><span className="cc-caption" role="status" style={{ paddingBottom: 10 }}>{rows.length} of {records.Patient.length} patients</span></div>
      {rows.length ? <DataTable caption="Patients" columns={columns} rows={rows} rowKey={(p) => p.id} /> : <StateMessage tone="neutral" title="No patients match" action="Clear search" onAction={() => setQ('')}>Check the spelling, or search by condition.</StateMessage>}</Panel>
  </>;
}

export function Trends({ chart }: { chart: Chart }) {
  const options = ([['bp', CODES.bp, 'Blood pressure'], ['a1c', CODES.a1c, 'HbA1c'], ['weight', CODES.weight, 'Weight'], ['ldl', CODES.ldl, 'LDL']] as const).filter(([, code]) => series(chart, code).length > 0);
  const [picked, setPicked] = useState<string>();
  const key = options.find(([k]) => k === picked)?.[0] ?? options[0]?.[0];
  const opt = options.find(([k]) => k === key);
  if (!opt) return <Panel title="Health trends"><StateMessage tone="neutral" title="No measurements yet">Values recorded during a visit appear here.</StateMessage></Panel>;
  const s = series(chart, opt[1]);
  // Year is shown only when the series crosses one, so two points never share a label by accident.
  const years = new Set(s.map((o) => toDate(o.effectiveDateTime).getFullYear())).size > 1;
  const label = (d?: string) => (years ? fmtDate(d) : fmtDay(d));
  const goal = key === 'bp' ? bpGoal(chart) : undefined;
  const data: TrendPoint[] = s.map((o) => ({ date: label(o.effectiveDateTime), ...(key === 'bp' ? { systolic: part(o, CODES.systolic)!, diastolic: part(o, CODES.diastolic)! } : { value: o.valueQuantity!.value! }) }));
  const lines: TrendSeries[] = key === 'bp' ? [{ key: 'systolic', label: 'Systolic', target: goal?.s }, { key: 'diastolic', label: 'Diastolic', target: goal?.d }] : [{ key: 'value', label: opt[2] }];
  const all = data.flatMap((d) => lines.map((l) => Number(d[l.key]))).concat(goal ? [goal.s, goal.d] : []);
  const step = key === 'bp' ? 20 : key === 'weight' ? 5 : 1;
  const domain: [number, number] = [Math.floor(Math.min(...all) / step - 0.5) * step, Math.ceil(Math.max(...all) / step + 0.5) * step];
  return <section className="cc-panel" aria-label="Health trends">
    {options.length > 1 && <SegmentedControl size="xs" mb="sm" value={key} onChange={setPicked} data={options.map(([value, , l]) => ({ value, label: l }))} aria-label="Measure" />}
    {data.length === 1 ? <StateMessage tone="neutral" title={`One ${opt[2]} value`}>{`${valueText(s[0])} on ${fmtDate(s[0].effectiveDateTime)}. A trend needs at least two.`}</StateMessage>
      : <TrendChart key={key} title={opt[2]} unit={key === 'bp' ? 'mmHg' : s[0].valueQuantity!.unit!} data={data} lines={lines} domain={domain} />}
    {goal && <p className="cc-caption">Dashed lines show the goal stored in this patient’s record.</p>}
  </section>;
}

export function PatientMetrics({ chart }: { chart: Chart }) {
  return <Panel><div className="cc-metrics">{([[CODES.bp, 'Blood pressure'], [CODES.pulse, 'Heart rate'], [CODES.a1c, 'HbA1c'], [CODES.egfr, 'Kidney function']] as const).map(([code, label]) => {
    const o = latest(chart, code); if (!o) return <Metric key={code} label={label} value="No result" tone="neutral" note="Not recorded" when="No date" />;
    const st = standing(o, chart);
    return <Metric key={code} label={label} value={code === CODES.bp ? bpText(o) : String(o.valueQuantity?.value)} unit={code === CODES.bp ? 'mmHg' : o.valueQuantity?.unit} tone={st?.tone ?? 'neutral'} note={st?.label ?? 'No goal set'} when={fmtDate(o.effectiveDateTime)} />;
  })}</div></Panel>;
}

export function MedicationTable({ chart, action }: { chart: Chart; action?: (m: Chart['medications'][number]) => React.ReactNode }) {
  const columns: Column<Chart['medications'][number]>[] = [
    { key: 'name', header: 'Medication', cell: (m) => <strong>{m.medicationCodeableConcept?.text}</strong> }, { key: 'dose', header: 'Dose as recorded', cell: (m) => m.dosageInstruction?.[0]?.text },
    { key: 'status', header: 'Status', cell: (m) => <StatusBadge tone={m.status === 'active' ? 'success' : 'neutral'}>{m.status === 'active' ? 'Active' : 'Stopped'}</StatusBadge> },
    { key: 'date', header: 'Recorded', sort: (m) => m.authoredOn ?? '', cell: (m) => fmtDate(m.authoredOn) }];
  if (action) columns.push({ key: 'action', header: 'Action', cell: action });
  return chart.medications.length ? <DataTable caption="Medications" columns={columns} rows={chart.medications} rowKey={(m) => m.id} /> : <StateMessage tone="neutral" title="No medication list">Not recorded. This does not mean the patient takes nothing.</StateMessage>;
}

export function PatientPage() {
  const { id = '' } = useParams();
  const { records } = useStore();
  const visit = useVisit();
  const [booking, setBooking] = useState(false);
  const chart = chartOf(records, id), p = chart.patient;
  if (!p) return <Missing what="Patient" />;
  const missing = gaps(chart), known = chart.allergies.filter((a) => a.reaction);
  const today = chart.appointments.find((a) => isoDay(a.start) === isoDay(new Date()) && ['booked', 'arrived', 'checked-in'].includes(a.status));
  const labs = chart.observations.filter((o) => ([CODES.a1c, CODES.egfr, CODES.ldl] as string[]).includes(codeOf(o) ?? '')).reverse();
  const history = [
    ...chart.encounters.filter((e) => e.status === 'finished').map((e) => ({ id: e.id, date: e.period?.start, title: e.reasonCode?.[0]?.text ?? 'Visit', text: chart.notes.filter((n) => n.encounter?.reference === `Encounter/${e.id}` && n.status === 'completed').map(noteText).join(' ') || 'No note was written.' })),
    ...chart.conditions.map((c) => ({ id: c.id, date: c.recordedDate, title: `${c.code?.text} recorded`, text: '' })),
    ...chart.messages.map((m) => ({ id: m.id, date: m.sent, title: 'Patient message', text: m.payload?.[0]?.contentString ?? '' })),
  ].sort((a, b) => +toDate(b.date) - +toDate(a.date));
  const labColumns: Column<Of<'Observation'>>[] = [
    { key: 'test', header: 'Test', cell: (o) => <strong>{o.code.text}</strong> }, { key: 'value', header: 'Result', numeric: true, cell: valueText }, { key: 'range', header: 'Reference range', numeric: true, cell: (o) => rangeText(o) },
    { key: 'flag', header: 'Compared with range', cell: (o) => { const s = standing(o); return s && <StatusBadge tone={s.tone}>{s.label}</StatusBadge>; } }, { key: 'date', header: 'Date', sort: (o) => o.effectiveDateTime ?? '', cell: (o) => fmtDate(o.effectiveDateTime) }];
  return (
    <>
      <PageHead title={nameOf(p)} sub={<>{describe(p)}. Born {fmtDate(p.birthDate)}. Phone {p.telecom?.[0]?.value ?? 'not recorded'}.</>}>
        <Button variant="default" leftSection={<IconCalendarPlus size={18} />} onClick={() => setBooking(true)}>Book</Button>
        {today?.status === 'booked' ? <Button onClick={() => visit.checkIn(today)}>Check in</Button> : today && <Button onClick={() => visit.start(today)}>{today.status === 'arrived' ? 'Start visit' : 'Continue visit'}</Button>}
      </PageHead>
      <div className="pg-tags">{chart.conditions.map((c) => <span className="cc-tag" key={c.id}>{c.code?.text}</span>)}{today && <span className="cc-caption">Today, {fmtTime(today.start)}: {today.description}, {apptStatus[today.status]?.label.toLowerCase()}</span>}</div>
      <div className="pg-stack">
        {!chart.allergies.length ? <ClinicalAlert tone="critical" title="Allergy status is not recorded">Medication records cannot be checked against allergies.</ClinicalAlert>
          : known.length > 0 && <ClinicalAlert tone="warning" title={`Allergy: ${known.map((a) => `${a.code?.text} (${a.reaction?.[0].manifestation[0].text?.toLowerCase()})`).join(', ')}`} />}
        <PatientMetrics chart={chart} />
        <div className="pg-two">
          <Trends chart={chart} />
          <div className="pg-stack">
            <Panel title="Not in the record">{missing.length ? <ul className="pg-plain">{missing.map((m) => <li key={m}>{m}</li>)}</ul> : <p>Nothing on the checklist is missing.</p>}<p className="cc-caption pg-top">A fixed checklist, not AI.</p></Panel>
            <Panel title="Open tasks">{chart.tasks.filter((t) => t.status !== 'completed').length ? <ul className="pg-plain">{chart.tasks.filter((t) => t.status !== 'completed').map((t) => <li key={t.id}>{t.description}, {fmtDay(t.restriction?.period?.end)}</li>)}</ul> : <p>No open tasks.</p>}</Panel>
          </div>
        </div>
        <Panel title="Medications"><MedicationTable chart={chart} /></Panel>
        <Panel title="Lab results">{labs.length ? <DataTable caption="Lab results" columns={labColumns} rows={labs} rowKey={(o) => o.id} /> : <StateMessage tone="neutral" title="No lab results">None are recorded for this patient.</StateMessage>}</Panel>
        <Panel title="History">{history.length ? <ol className="pg-history">{history.map((h) => <li key={h.id}><span className="pg-num">{fmtDate(h.date)}</span><div><strong>{h.title}</strong>{h.text && <p>{h.text}</p>}</div></li>)}</ol> : <p>No history is recorded.</p>}</Panel>
      </div>
      <BookingModal opened={booking} onClose={() => setBooking(false)} patientId={id} />
    </>
  );
}
