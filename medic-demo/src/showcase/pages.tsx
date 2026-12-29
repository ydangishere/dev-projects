import './showcase.css';
import { Button, Checkbox, NumberInput, Select, Textarea, TextInput } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconArmchair, IconCalendarPlus, IconSearch, IconStethoscope } from '@tabler/icons-react';
import { type ReactNode, useState } from 'react';
import { Link } from 'react-router';
import { AiSummary } from '../components/AiSummary';
import { PatientCard, QuickAction, VisitCard } from '../components/clinical';
import { TrendChart } from '../components/TrendChart';
import { CheckList, ClinicalAlert, type Column, DataTable, Eyebrow, LoadingState, Metric, Panel, StateMessage, StatusBadge } from '../components/ui';
import { contrast } from '../design/contrast';
import { color, palette, radius, ramp, series, space, status, type } from '../design/tokens';
import { bp, findings, missing, sources, type Visit, visits } from './data';

const Intro = ({ title, children }: { title: string; children: ReactNode }) => <div className="sc-intro"><h1>{title}</h1><p>{children}</p></div>;
const Section = ({ title, note, children }: { title: string; note?: string; children: ReactNode }) => (
  <section className="sc-section"><h2>{title}</h2><p>{note}</p>{children}</section>
);
const Swatch = ({ hex, name, use }: { hex: string; name: string; use: string }) => (
  <div className="sc-swatch"><i style={{ background: hex }} /><strong>{name}</strong><code>{hex}</code><span className="cc-caption">{use}</span></div>
);

export function BrandPage() {
  return (
    <>
      <div className="sc-hero">
        <Eyebrow>Brand style guide</Eyebrow>
        <h1>A clinical workspace that <span className="cc-em">stays calm and clear</span></h1>
        <p>Ink for structure, lavender for emphasis and AI, pink for links. Built so a doctor can read one patient on one screen.</p>
        <Button size="md" component={Link} to="/components">See the components</Button>
      </div>
      <Section title="Colors" note="The base palette and where each color is used.">
        <div className="sc-swatches">
          <Swatch hex={palette.pink} name="Pink" use="Brand mark" />
          <Swatch hex={palette.pinkDark} name="Deep pink" use="Links, sources, End visit" />
          <Swatch hex={palette.lavender} name="Lavender" use="Checks, accents, hover" />
          <Swatch hex={palette.ink} name="Ink" use="Header, buttons, current visit" />
          <Swatch hex={palette.aubergine} name="Aubergine" use="Headings" />
          <Swatch hex={palette.secondaryText} name="Slate purple" use="Body text" />
          <Swatch hex={palette.line} name="Line" use="Borders" />
          <Swatch hex={palette.canvas} name="Canvas" use="Soft bands and tags" />
        </div>
      </Section>
      <Section title="Signature elements" note="The details that make a screen recognisable, rebuilt as components.">
        <div className="sc-grid">
          <div className="sc-6 sc-tint"><Eyebrow>Evidence</Eyebrow><h2 className="sc-big">Every claim. <span className="cc-em">Its source.</span></h2>
            <CheckList items={['Uppercase label between two short lines', 'Heavy headline with one lavender phrase', 'White check on a lavender circle', 'Pale lavender gradient, 40 px corners']} /></div>
          <div className="sc-6 sc-stack">
            <Panel title="Actions"><div className="sc-row"><Button component={Link} to="/ai-review">Review a draft</Button><Button variant="default" component={Link} to="/states">Browse states</Button><Link to="/foundations">View tokens</Link></div></Panel>
            <Panel title="Card"><p>White, a hairline border, 20 px corners and a very soft violet shadow.</p></Panel>
            <Panel title="Header"><p>Ink bar, white text, and an outlined pill on the current page. The white work surface curves up into it.</p></Panel>
          </div>
        </div>
      </Section>
      <Section title="Adjustments for legibility and safety" note="Where the base palette and type are changed for clinical use.">
        <Panel>
          {[
            ['Lavender headline text, #8F9AFF', `One step deeper. The base lavender is ${contrast(palette.lavender, '#FFFFFF').toFixed(1)}:1 on white; the text color is ${contrast(color.textEmphasis, '#FFFFFF').toFixed(1)}:1, and only at large sizes.`],
            ['Pink links, #FF0283', `Deep pink is used instead. It lifts contrast on white from ${contrast(palette.pink, '#FFFFFF').toFixed(1)}:1 to ${contrast(color.link, '#FFFFFF').toFixed(1)}:1.`],
            ['Muted purple text, #776E91', `Slightly darker, ${contrast(color.textMuted, color.surfaceSunken).toFixed(1)}:1 on grey instead of ${contrast(palette.bodyText, color.surfaceSunken).toFixed(1)}:1.`],
            ['Compact type', 'Headlines are 34 px and text is 14 px, so one patient fits on one screen.'],
            ['Pink near clinical data', 'Links and End visit only. Alerts keep their own red, an icon and a word.'],
          ].map(([a, b]) => <div className="sc-move" key={a}><strong>{a}</strong><span>{b}</span></div>)}
        </Panel>
      </Section>
    </>
  );
}

const pairs: [string, string, string, number][] = [
  ['Text on canvas', color.text, color.canvas, 4.5], ['Muted text on sunken', color.textMuted, color.surfaceSunken, 4.5],
  ['Pink link on AI tint', color.link, color.tintDeep, 4.5], ['Uppercase label on tint', color.eyebrow, color.tintDeep, 4.5], ['Lavender emphasis, large text', color.textEmphasis, color.surface, 3], ['End visit label', '#FFFFFF', color.endAction, 4.5], ['Button label', '#FFFFFF', color.action, 4.5],
  ['Menu text on ink', color.textMutedOnChrome, color.chrome, 4.5], ['Input border on white', color.lineControl, color.surface, 3],
  ['Focus ring on canvas', color.focus, color.canvas, 3],
];

export function FoundationsPage() {
  return (
    <>
      <Intro title="Foundations">Tokens live in one file, <code>src/design/tokens.ts</code>. The Mantine theme and every CSS variable are generated from it.</Intro>
      <Section title="Core ramps" note="Ink for structure and action. Iris, a lavender ramp, for labels, selection and AI. Pink is kept to the mark, links and End visit.">
        {(['ink', 'iris'] as const).map((k) => (
          <div key={k} style={{ marginBottom: 16 }}><h4 style={{ marginBottom: 6 }}>{k === 'ink' ? 'Ink' : 'Iris'}</h4>
            <div className="sc-ramp">{ramp[k].map((hex, i) => <span key={hex} style={{ background: hex, color: contrast(hex, '#FFFFFF') > 4.5 ? '#FFFFFF' : '#14142B' }}>{i}<br />{hex}</span>)}</div></div>
        ))}
      </Section>
      <Section title="Status" note="Five meanings, each with its own icon and word. Status colors are never used for decoration or chart lines.">
        <Panel><div className="sc-row">{(Object.keys(status) as (keyof typeof status)[]).map((t) => <StatusBadge key={t} tone={t}>{{ critical: 'Critical', warning: 'Needs attention', success: 'Complete', info: 'In progress', neutral: 'Not started' }[t]}</StatusBadge>)}</div></Panel>
      </Section>
      <Section title="Chart colors" note="Three, in fixed order. Checked for red-green and blue-yellow color blindness. A fourth measure goes in a second chart.">
        <div className="sc-swatches">{series.map((h, i) => <Swatch key={h} hex={h} name={`Series ${i + 1}`} use={['Primary measure', 'Second measure', 'Third measure'][i]} />)}</div>
      </Section>
      <Section title="Contrast" note="Calculated from the tokens on this page, and enforced by an automated test.">
        <Panel flush><DataTable caption="Contrast ratios" rowKey={(r) => r[0]} rows={pairs} columns={[
          { key: 'pair', header: 'Pair', cell: (r) => r[0] },
          { key: 'sample', header: 'Sample', cell: (r) => <span style={{ background: r[2], color: r[1], padding: '4px 12px', borderRadius: 8, border: `1px solid ${color.line}` }}>{r[3] === 3 ? '●' : 'Sample'}</span> },
          { key: 'need', header: 'Required', numeric: true, cell: (r) => `${r[3]}:1` },
          { key: 'got', header: 'Measured', numeric: true, sort: (r) => contrast(r[1], r[2]), cell: (r) => `${contrast(r[1], r[2]).toFixed(1)}:1` },
        ]} /></Panel>
      </Section>
      <Section title="Type" note="Be Vietnam Pro for language, Inter for numbers that need to line up.">
        <Panel>{Object.entries(type).map(([k, t]) => (
          <div className="sc-type" key={k}><span style={{ fontSize: t.size, lineHeight: `${t.line}px`, fontWeight: t.weight }}>Blood pressure, Huyết áp 138/86</span><span><strong>{k}</strong> {t.size}/{t.line}, {t.weight}<br /><span className="cc-caption">{t.use}</span></span></div>
        ))}</Panel>
      </Section>
      <Section title="Space and shape" note="A 4 px scale. Containers are rounder than controls; only buttons, badges and menu items are pills.">
        <div className="sc-grid">
          <div className="sc-6"><Panel title="Spacing">{Object.entries(space).map(([k, v]) => <div className="sc-space" key={k}><span className="sc-hex" style={{ width: 70 }}>{k}: {v} px</span><i style={{ width: v * 3 }} /></div>)}</Panel></div>
          <div className="sc-6"><Panel title="Radius"><div className="sc-row">{Object.entries(radius).map(([k, v]) => <div key={k} style={{ width: 112, height: 72, border: `1.5px solid ${color.lineControl}`, borderRadius: v, display: 'grid', placeContent: 'center', textAlign: 'center' }}><span>{k}</span><span className="cc-caption">{v === 999 ? 'full' : `${v} px`}</span></div>)}</div></Panel></div>
        </div>
      </Section>
    </>
  );
}

const visitColumns: Column<Visit>[] = [
  { key: 'time', header: 'Time', sort: (v) => v.time, cell: (v) => <span className="sc-hex">{v.time}</span> },
  { key: 'patient', header: 'Patient', sort: (v) => v.patient, cell: (v) => <><strong>{v.patient}</strong><br /><span className="cc-caption">{v.age} years</span></> },
  { key: 'reason', header: 'Reason', cell: (v) => v.reason },
  { key: 'status', header: 'Status', cell: (v) => <StatusBadge tone={v.tone}>{v.status}</StatusBadge> },
  { key: 'wait', header: 'Waiting', numeric: true, sort: (v) => v.wait, cell: (v) => (v.wait ? `${v.wait} min` : 'None') },
];

export function ComponentsPage() {
  const [q, setQ] = useState('');
  const [st, setSt] = useState<string | null>(null);
  const [sys, setSys] = useState<string | number>('');
  const [saved, setSaved] = useState(false);
  const rows = visits.filter((v) => (v.patient + v.reason).toLowerCase().includes(q.toLowerCase()) && (!st || v.status === st));
  const sysError = sys !== '' && (Number(sys) < 60 || Number(sys) > 260) ? 'Enter a value from 60 to 260 mmHg' : undefined;
  return (
    <>
      <Intro title="Components">Sort, filter, type and switch views to try them. All people and values are synthetic.</Intro>
      <Section title="Workspace pieces" note="Modelled on the product screens: patient card, current visit and quick actions.">
        <div className="sc-grid">
          <div className="sc-4"><PatientCard name="Demo Patient A" details="58 years, female" tags={['Hypertension', 'Type 2 diabetes']} facts={[
            { label: 'Last BP', value: '138/86 mmHg', when: '22 Dec 2026' }, { label: 'Heart rate', value: '74 bpm', when: '22 Dec 2026' },
            { label: 'HbA1c', value: '7.6%', when: '2 Dec 2026' }, { label: 'Kidney function', value: 'No result', when: 'Past 12 months' }]} /></div>
          <div className="sc-4"><VisitCard startAt={77} /></div>
          <div className="sc-4"><Panel title="Quick actions"><div className="cc-actions">
            {([[IconArmchair, 'Waiting room', 3], [IconStethoscope, 'New visit'], [IconSearch, 'Find patient'], [IconCalendarPlus, 'Book']] as const).map(([icon, label, count]) => (
              <QuickAction key={label} icon={icon} label={label} count={count} onClick={() => notifications.show({ title: label, message: 'Opens in the full app, which is the next step.', color: 'iris.6' })} />))}
          </div></Panel></div>
        </div>
      </Section>
      <Section title="Actions" note="One ink button per view for the main action. Everything else steps back.">
        <Panel><div className="sc-row">
          <Button leftSection={<IconCalendarPlus size={18} />}>Start consultation</Button><Button variant="default">Reschedule</Button><Button variant="subtle">Cancel</Button><Button disabled>Sign note</Button>
          <Button variant="default" onClick={() => notifications.show({ title: 'Task created', message: 'Follow-up call, due 4 January.', color: 'iris.6' })}>Create task</Button>
        </div></Panel>
      </Section>
      <Section title="Alerts" note="Critical alerts say what was found and where. They never recommend a treatment.">
        <div className="sc-grid">
          <div className="sc-12"><ClinicalAlert tone="critical" title="Allergy status is not recorded" action={<Button variant="default" size="xs">Record allergies</Button>}>Medication records cannot be checked against allergies.</ClinicalAlert></div>
          <div className="sc-6"><ClinicalAlert tone="warning" title="Two records disagree">Metformin dose differs between the medication list and the last note.</ClinicalAlert></div>
          <div className="sc-6"><ClinicalAlert tone="info" title="Lab result arrived">HbA1c from 2 December is ready to review.</ClinicalAlert></div>
        </div>
      </Section>
      <Section title="Patient measures" note="Value first, then its meaning, then its age. A clinical number never appears without a date.">
        <Panel><div className="cc-metrics">
          <Metric label="Blood pressure" value="138/86" unit="mmHg" tone="warning" note="Above target" when="22 Dec 2026" />
          <Metric label="HbA1c" value="7.6" unit="%" tone="warning" note="Above range" when="2 Dec 2026" />
          <Metric label="Heart rate" value="74" unit="bpm" tone="success" note="In range" when="22 Dec 2026" />
          <Metric label="Kidney function" value="No result" tone="neutral" note="Missing" when="Nothing in the past 12 months" />
        </div></Panel>
      </Section>
      <Section title="Trend chart" note="Targets are named on the chart. Hover for exact values, or switch to the table.">
        <Panel><TrendChart title="Blood pressure" unit="mmHg" data={bp} domain={[60, 180]} lines={[{ key: 'systolic', label: 'Systolic', target: 130 }, { key: 'diastolic', label: 'Diastolic', target: 80 }]} />
          <p className="cc-caption" style={{ marginTop: 8 }}>Illustrative targets for this demo, not clinical guidance.</p></Panel>
      </Section>
      <Section title="Table and filters" note="Filters sit in one row above the data they change.">
        <Panel>
          <div className="cc-filters" style={{ marginBottom: 12 }}>
            <TextInput label="Search" placeholder="Patient or reason" leftSection={<IconSearch size={16} />} value={q} onChange={(e) => setQ(e.currentTarget.value)} w={260} />
            <Select label="Status" placeholder="All" clearable clearButtonProps={{ 'aria-label': 'Clear status' }} data={visits.map((v) => v.status)} value={st} onChange={setSt} w={200} />
            <span className="cc-caption" role="status" style={{ paddingBottom: 10 }}>{rows.length} of {visits.length} appointments</span>
          </div>
          {rows.length ? <DataTable caption="Today’s appointments" columns={visitColumns} rows={rows} rowKey={(v) => v.time} />
            : <StateMessage tone="neutral" title="No appointments match" action="Clear filters" onAction={() => { setQ(''); setSt(null); }}>Try another name or status.</StateMessage>}
        </Panel>
      </Section>
      <Section title="Form" note="Labels stay visible. Errors say what to enter. Units are part of the label.">
        <Panel><form className="sc-grid" onSubmit={(e) => { e.preventDefault(); if (!sysError && sys !== '') setSaved(true); }}>
          <div className="sc-4"><NumberInput label="Systolic pressure (mmHg)" value={sys} onChange={(v) => { setSys(v); setSaved(false); }} error={sysError} required hideControls /></div>
          <div className="sc-4"><Select label="Position" data={['Seated', 'Standing', 'Lying down']} defaultValue="Seated" allowDeselect={false} /></div>
          <div className="sc-4"><TextInput label="Measured by" defaultValue="Demo Nurse" /></div>
          <div className="sc-12"><Textarea label="Note" description="Visible to the care team" autosize minRows={2} /></div>
          <div className="sc-12"><Checkbox label="Repeat measurement at the end of the visit" /></div>
          <div className="sc-12 sc-row"><Button type="submit">Save measurement</Button><span role="status">{saved && <StatusBadge tone="success">Measurement saved in this demo</StatusBadge>}</span></div>
        </form></Panel>
      </Section>
    </>
  );
}

export function AiPage() {
  const [run, setRun] = useState(0);
  return (
    <>
      <Intro title="AI review">AI drafts, the clinician decides. A dashed edge means nobody has confirmed the content yet. It turns solid only after every finding has been reviewed.</Intro>
      <div className="sc-grid">
        <div className="sc-8"><AiSummary key={run} findings={findings} sources={sources} missing={missing} clinician="Dr. Demo" origin="Simulated output, no model was called" /></div>
        <div className="sc-4"><Panel title="Rules built into the component">
          <CheckList items={[
            'A finding with no source is labelled “No source found” and cannot be accepted as written.',
            'Certainty is shown in words. There are no percentage scores, because they suggest a precision the model does not have.',
            'Conflicting records are shown side by side, not resolved.',
            'Missing information has its own list.',
            'Rejected findings are never saved.',
            'It reports what is in the record. It does not diagnose or prescribe.',
          ]} />
          <Button variant="default" size="xs" mt="md" onClick={() => setRun(run + 1)}>Reset demo</Button>
        </Panel></div>
      </div>
    </>
  );
}

export function StatesPage() {
  const [loading, setLoading] = useState(true);
  return (
    <>
      <Intro title="States">Every data panel has four other faces. Each says what happened and what to do next.</Intro>
      <div className="sc-grid">
        <div className="sc-6"><Panel title="Loading" meta={<Button size="xs" variant="subtle" onClick={() => setLoading(!loading)}>{loading ? 'Finish loading' : 'Load again'}</Button>}>
          {loading ? <LoadingState label="Loading lab results" /> : <p>HbA1c, 2 December 2026: 7.6%</p>}</Panel></div>
        <div className="sc-6"><Panel title="Empty"><StateMessage tone="neutral" title="No appointments today" action="Open calendar">New bookings will appear here.</StateMessage></Panel></div>
        <div className="sc-6"><Panel title="Error"><StateMessage tone="critical" title="Lab results did not load" action="Try again">The rest of the chart is up to date. Do not assume there are no results.</StateMessage></Panel></div>
        <div className="sc-6"><Panel title="Success"><StateMessage tone="success" title="Note signed" action="Plan follow-up">Saved to the patient record.</StateMessage></Panel></div>
      </div>
    </>
  );
}
