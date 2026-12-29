import { Button, NumberInput, Textarea } from '@mantine/core';
import { createReference } from '@medplum/core';
import type { ClinicalImpression, Provenance, QuestionnaireResponse } from '@medplum/fhirtypes';
import { IconSparkles } from '@tabler/icons-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { replay } from '../ai/recorded';
import { draftSummary, MODEL } from '../ai/summary';
import { HOSTED } from '../hosted';
import type { Certainty, Finding } from '../components/aiReview';
import { AiSummary } from '../components/AiSummary';
import { PatientCard, VisitCard } from '../components/clinical';
import { ClinicalAlert, Panel, StatusBadge } from '../components/ui';
import { bpText, chartOf, describe, gaps, latest, nameOf, NOTE_FIELDS, noteField, type Of, sourcesOf, valueText } from '../data/chart';
import { fmtDate, toDate } from '../data/dates';
import { bpObservation, CODES, LOINC } from '../data/seed';
import { useStore } from '../data/store';
import { updateEncounterStatus } from '../medplum/encounter';
import { MedicationTable, Trends } from './Patients';
import { Missing, PageHead, VisitSteps } from './shared';

const FIELD_HELP: Record<string, string> = { subjective: 'What the patient reports', objective: 'Measurements and examination', assessment: 'Your clinical judgement', plan: 'What you decided with the patient' };

export function useVisitRecords(id: string) {
  const { records } = useStore();
  const encounter = records.Encounter.find((e) => e.id === id);
  const at = (x: { encounter?: { reference?: string } }) => x.encounter?.reference === `Encounter/${id}`;
  return { encounter, chart: chartOf(records, encounter?.subject?.reference?.slice(8) ?? ''), note: records.QuestionnaireResponse.find(at), impression: records.ClinicalImpression.find(at), appointmentId: encounter?.appointment?.[0]?.reference?.slice(12) };
}

/** Reviewed findings are stored as FHIR; this reads them back for display. */
export const savedFindings = (c: ClinicalImpression): Finding[] => (c.finding ?? []).map((f, i) => {
  const [decision, certainty] = f.itemCodeableConcept?.coding ?? [];
  return { id: `f${i + 1}`, text: f.itemCodeableConcept?.text ?? '', decision: decision?.code as Finding['decision'], original: decision?.display, certainty: certainty?.code as Certainty, sourceIds: f.basis?.split(' ').filter(Boolean) ?? [] };
});

export function ConsultationPage() {
  const { id = '' } = useParams();
  const { encounter, chart } = useVisitRecords(id);
  if (!encounter || !chart.patient) return <Missing what="Visit" />;
  return <Consultation key={id} encounter={encounter} />;
}

function Consultation({ encounter }: { encounter: Of<'Encounter'> }) {
  const { run, doctor } = useStore();
  const go = useNavigate();
  const { chart, note, impression, appointmentId } = useVisitRecords(encounter.id);
  const patient = chart.patient!;
  const subject = { ...createReference(patient), display: nameOf(patient) };
  const signed = note?.status === 'completed', finished = encounter.status === 'finished';
  const [text, setText] = useState(() => Object.fromEntries(NOTE_FIELDS.map(([k]) => [k, noteField(note, k)])));
  const [problem, setProblem] = useState('');
  const [savedAt, setSavedAt] = useState<string>();
  const stored = useRef(JSON.stringify(text));

  const saveNote = async (status: 'in-progress' | 'completed') => {
    const body: QuestionnaireResponse = { resourceType: 'QuestionnaireResponse', status, subject, encounter: createReference(encounter), author: createReference(doctor), authored: new Date().toISOString(),
      item: NOTE_FIELDS.filter(([k]) => text[k].trim()).map(([linkId, label]) => ({ linkId, text: label, answer: [{ valueString: text[linkId].trim() }] })) };
    const ok = await run(async (m) => {
      // Look the note up again: an earlier autosave may have created it after this page last rendered.
      const existing = (await m.searchResources('QuestionnaireResponse', '_count=1000', { cache: 'no-cache' })).find((n) => n.encounter?.reference === `Encounter/${encounter.id}`);
      return existing ? m.updateResource({ ...body, id: existing.id }) : m.createResource(body);
    }, status === 'completed' ? 'Note signed' : undefined);
    if (ok) { stored.current = JSON.stringify(text); setSavedAt(new Date().toTimeString().slice(0, 5)); }
    return !!ok;
  };
  const autosave = () => { if (JSON.stringify(text) !== stored.current) void saveNote('in-progress'); };
  const sign = async () => {
    const empty = NOTE_FIELDS.filter(([k]) => (k === 'assessment' || k === 'plan') && !text[k].trim()).map(([, l]) => l.toLowerCase());
    if (empty.length) { setProblem(`Write the ${empty.join(' and ')} before signing.`); return; }
    setProblem('');
    if (await saveNote('completed')) go(`/visits/${encounter.id}/plan`);
  };
  const end = async () => {
    if (!signed) { setProblem('Sign the note before ending the visit.'); document.getElementById('note')?.scrollIntoView({ block: 'center' }); return false; }
    return !!(await run((m) => updateEncounterStatus(m, encounter.id, appointmentId, 'finished'), 'Visit completed'));
  };
  const bp = latest(chart, CODES.bp), pulse = latest(chart, CODES.pulse), a1c = latest(chart, CODES.a1c);
  const fact = (label: string, o: Of<'Observation'> | undefined, value?: string) => ({ label, value: o ? (value ?? valueText(o)) : 'No result', when: o ? fmtDate(o.effectiveDateTime) : 'Not recorded' });
  const known = chart.allergies.filter((a) => a.reaction);

  return (
    <>
      <VisitSteps at={finished ? 3 : 1} />
      <PageHead title="Consultation" sub={encounter.reasonCode?.[0]?.text}>
        <Button variant="default" component={Link} to={`/patients/${patient.id}`}>Full record</Button>
        <Button variant={signed ? 'filled' : 'default'} component={Link} to={`/visits/${encounter.id}/plan`}>Treatment and follow-up</Button>
      </PageHead>
      <div className="pg-consult">
        <div className="pg-stack">
          <PatientCard name={nameOf(patient)} details={describe(patient)} tags={chart.conditions.map((c) => c.code?.text ?? '')} facts={[
            fact('Last BP', bp, bp && `${bpText(bp)} mmHg`), fact('Heart rate', pulse), fact('HbA1c', a1c), { label: 'Allergies', value: !chart.allergies.length ? 'Not recorded' : known.map((a) => a.code?.text).join(', ') || 'None known', when: chart.allergies[0] ? fmtDate(chart.allergies[0].recordedDate) : 'Ask the patient' }]} />
          {encounter.status === 'in-progress' && <VisitCard pausable={false} startAt={Math.max(0, Math.floor((Date.now() - +toDate(encounter.period?.start)) / 1000))} onEnd={end} />}
          {!finished && <Vitals subject={subject} encounterId={encounter.id} />}
          <AllergyForm missing={!chart.allergies.length && !finished} subject={subject} />
        </div>
        <div className="pg-stack">
          <Summary encounter={encounter} locked={signed || finished} impression={impression} />
          <section className="cc-panel" id="note" aria-label="Clinical note">
            <header className="cc-panel-head"><h2>Clinical note</h2>{signed ? <StatusBadge tone="success">Signed</StatusBadge> : <span className="cc-caption" role="status">{savedAt ? `Draft saved ${savedAt}` : 'Saves as you go'}</span>}</header>
            {impression && <p className="pg-hint">{impression.finding?.length ?? 0} reviewed findings are attached to this note.</p>}
            <form className="pg-form" noValidate onSubmit={(e) => { e.preventDefault(); void sign(); }}>
              {NOTE_FIELDS.map(([k, label]) => <Textarea key={k} label={label} description={FIELD_HELP[k]} autosize minRows={2} readOnly={signed} value={text[k]} required={k === 'assessment' || k === 'plan'}
                onChange={(e) => { const v = e.currentTarget.value; setText((t) => ({ ...t, [k]: v })); }} onBlur={() => !signed && autosave()} />)}
              {problem && <ClinicalAlert tone="critical" title={problem} />}
              {!signed && <div className="pg-row"><Button type="submit">Sign note</Button><span className="cc-caption">Signed as {nameOf(doctor)}. A signed note cannot be edited in this demo.</span></div>}
            </form>
          </section>
          <Trends chart={chart} />
          <Panel title="Medications"><MedicationTable chart={chart} /></Panel>
        </div>
      </div>
    </>
  );
}

function Summary({ encounter, locked, impression }: { encounter: Of<'Encounter'>; locked: boolean; impression?: Of<'ClinicalImpression'> }) {
  const { run, doctor, drafts, setDraft } = useStore();
  const { chart } = useVisitRecords(encounter.id);
  const reason = encounter.reasonCode?.[0]?.text ?? 'Visit';
  // The online demo cannot run the model, so it replays what the model wrote earlier for the same records.
  const saved = HOSTED ? replay(chart, reason) : undefined;
  const sources = saved?.sources ?? sourcesOf(chart), missing = gaps(chart), key = sources.map((s) => s.id).join();
  const draft = drafts[encounter.id];
  const [since, setSince] = useState<number | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [version, setVersion] = useState(0);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => { if (since === null) return; const t = setInterval(() => setSeconds(Math.floor((Date.now() - since) / 1000)), 500); return () => clearInterval(t); }, [since]);

  const generate = async () => {
    if (saved) { setDraft(encounter.id, { findings: saved.findings, origin: `Written by ${saved.model} on ${saved.recordedOn}, replayed here`, simulated: false, ms: 0, recorded: saved.recordedOn, key }); setVersion((v) => v + 1); return; }
    const c = new AbortController(); abort.current = c; setSeconds(0); setSince(Date.now());
    try { const d = await draftSummary(reason, sources, c.signal); if (!c.signal.aborted) { setDraft(encounter.id, { ...d, key }); setVersion((v) => v + 1); } }
    catch (e) { if (!c.signal.aborted) console.error(e); }
    finally { if (abort.current === c) setSince(null); }
  };
  const confirm = async (kept: Finding[]) => !!(await run(async (m) => {
    const subject = createReference(chart.patient!), now = new Date().toISOString();
    const saved = await m.createResource<ClinicalImpression>({ resourceType: 'ClinicalImpression', status: 'completed', subject, encounter: createReference(encounter), assessor: createReference(doctor), date: now, description: draft.simulated ? 'Simulated summary, reviewed by the clinician' : `Summary drafted by ${MODEL}${draft.recorded ? ` on ${draft.recorded} and replayed` : ''}, reviewed by the clinician`,
      finding: kept.map((f) => ({ itemCodeableConcept: { text: f.text, coding: [{ system: 'urn:care-concept:decision', code: f.decision, display: f.original }, { system: 'urn:care-concept:certainty', code: f.certainty }] }, basis: f.sourceIds.join(' ') })) });
    await m.createResource<Provenance>({ resourceType: 'Provenance', target: [createReference(saved)], recorded: now, agent: [
      { type: { text: 'Drafted by' }, who: { display: draft.simulated ? 'Simulated output' : `${MODEL} on Ollama${draft.recorded ? `, recorded ${draft.recorded}` : ''}` } }, { type: { text: 'Reviewed and confirmed by' }, who: createReference(doctor) }],
      entity: [...new Set(kept.flatMap((f) => f.sourceIds))].map((reference) => ({ role: 'source', what: { reference } })) });
    return true;
  }, 'Reviewed findings added to the note'));

  if (impression) return <AiSummary key="saved" findings={savedFindings(impression)} sources={sources} missing={missing} clinician={nameOf(doctor)} origin={impression.description ?? ''} initiallyConfirmed />;
  if (locked) return null;
  if (since !== null) return <section className="cc-ai pg-ai-start" aria-label="AI summary"><h2>Reading {sources.length} records</h2><p role="status">Usually takes 5 to 20 seconds. You can keep writing the note.</p><span className="pg-num" aria-hidden>{seconds} s</span><Button variant="default" onClick={() => { abort.current?.abort(); abort.current = null; setSince(null); }}>Stop</Button></section>;
  if (!draft) return <section className="cc-ai pg-ai-start" aria-label="AI summary"><h2>Summarize the record</h2><p>{saved ? `The online demo shows what ${saved.model} wrote earlier about ${saved.sources.length - saved.added.length} of this patient’s records, each finding linked to its source.` : HOSTED ? `No saved AI draft fits this record. The online demo shows simulated findings copied from ${sources.length} records instead.` : `${MODEL} on this computer drafts findings from ${sources.length} records, each linked to its source.`} You review every one before anything is saved.</p><Button leftSection={<IconSparkles size={18} />} onClick={() => void generate()}>Draft summary</Button></section>;
  return <div className="pg-stack">
    {draft.simulated && <ClinicalAlert tone="warning" title="Simulated AI output" action={HOSTED ? undefined : <Button size="xs" variant="default" onClick={() => void generate()}>Try the model again</Button>}>{HOSTED ? 'No AI wrote this. Recent records are repeated word for word to show the review steps. Run the app on your computer to use the real model.' : 'The local model could not be used. Recent records are repeated word for word instead.'}</ClinicalAlert>}
    {draft.recorded && <ClinicalAlert tone={saved?.added.length ? 'warning' : 'info'} title="Recorded AI output">{MODEL} wrote this on {draft.recorded}, not just now. Only the dates are updated to fit the demo calendar.{saved?.added.length ? ` It has not read ${saved.added.length === 1 ? 'the record' : `the ${saved.added.length} records`} added since: ${saved.added.map((s) => s.excerpt.replace(/\.( Reference range.*)?$/, '')).join('; ')}.` : ''}</ClinicalAlert>}
    {draft.key !== key && <ClinicalAlert tone="info" title="Records changed after this draft" action={<Button size="xs" variant="default" onClick={() => void generate()}>Draft again</Button>}>A new draft replaces your review so far.</ClinicalAlert>}
    <AiSummary key={version} findings={draft.findings} sources={sources} missing={missing} clinician={nameOf(doctor)} origin={draft.origin} onChange={(findings) => setDraft(encounter.id, { ...draft, findings })} onConfirm={confirm} />
  </div>;
}

const LIMITS = { sys: [60, 260, 'Systolic (mmHg)'], dia: [30, 160, 'Diastolic (mmHg)'], pulse: [30, 220, 'Heart rate (bpm)'] } as const;
function Vitals({ subject, encounterId }: { subject: { reference?: string }; encounterId: string }) {
  const { run } = useStore();
  const [v, setV] = useState<Record<keyof typeof LIMITS, string | number>>({ sys: '', dia: '', pulse: '' });
  const [tried, setTried] = useState(false);
  const error = (k: keyof typeof LIMITS) => { const [lo, hi] = LIMITS[k], n = v[k]; if (n === '') return k !== 'pulse' && tried ? 'Enter a value' : undefined; return Number(n) < lo || Number(n) > hi ? `Enter ${lo} to ${hi}` : k === 'dia' && v.sys !== '' && Number(n) >= Number(v.sys) ? 'Must be below systolic' : undefined; };
  const save = async () => {
    setTried(true);
    if (v.sys === '' || v.dia === '' || (['sys', 'dia', 'pulse'] as const).some(error)) return;
    const now = new Date().toISOString(), encounter = { reference: `Encounter/${encounterId}` };
    const ok = await run(async (m) => {
      await m.createResource({ ...bpObservation(undefined, subject as never, now, Number(v.sys), Number(v.dia)), encounter });
      if (v.pulse !== '') await m.createResource({ resourceType: 'Observation', status: 'final', subject: subject as never, encounter, effectiveDateTime: now, code: { text: 'Heart rate', coding: [{ system: LOINC, code: CODES.pulse }] }, category: [{ coding: [{ code: 'vital-signs' }] }], valueQuantity: { value: Number(v.pulse), unit: 'bpm' }, referenceRange: [{ low: { value: 60, unit: 'bpm' }, high: { value: 100, unit: 'bpm' } }] });
      return true;
    }, 'Measurements saved');
    if (ok) { setV({ sys: '', dia: '', pulse: '' }); setTried(false); }
  };
  return <Panel title="Record measurements"><form className="pg-form" noValidate onSubmit={(e) => { e.preventDefault(); void save(); }}>
    {(Object.keys(LIMITS) as (keyof typeof LIMITS)[]).map((k) => <NumberInput key={k} label={LIMITS[k][2]} value={v[k]} onChange={(n) => setV((x) => ({ ...x, [k]: n }))} error={error(k)} required={k !== 'pulse'} hideControls allowDecimal={false} allowNegative={false} />)}
    <Button type="submit" variant="default">Save measurements</Button></form></Panel>;
}

function AllergyForm({ missing, subject }: { missing: boolean; subject: { reference?: string } }) {
  const { run } = useStore();
  const [what, setWhat] = useState(''), [reaction, setReaction] = useState('');
  if (!missing) return null;
  const save = (text: string, r?: string) => run((m) => m.createResource({ resourceType: 'AllergyIntolerance', patient: subject as never, code: { text }, reaction: r ? [{ manifestation: [{ text: r }] }] : undefined, recordedDate: new Date().toISOString() }), 'Allergy status recorded');
  return <Panel title="Record allergies"><form className="pg-form" noValidate onSubmit={(e) => { e.preventDefault(); if (what.trim()) void save(what.trim(), reaction.trim() || 'Reaction not described'); }}>
    <Textarea autosize minRows={1} label="Allergic to" value={what} onChange={(e) => setWhat(e.currentTarget.value)} /><Textarea autosize minRows={1} label="Reaction" value={reaction} onChange={(e) => setReaction(e.currentTarget.value)} />
    <Button type="submit" variant="default" disabled={!what.trim()}>Save allergy</Button><Button variant="subtle" onClick={() => void save('No known allergies')}>No known allergies</Button></form></Panel>;
}
