import { Button } from '@mantine/core';
import { IconPlayerPause, IconPlayerPlay, IconPlayerStop, type Icon } from '@tabler/icons-react';
import { useEffect, useState } from 'react';

export interface PatientFact { label: string; value: string; when: string }

export function PatientCard({ name, details, tags, facts }: { name: string; details: string; tags: string[]; facts: PatientFact[] }) {
  const initials = name.split(' ').slice(-2).map((w) => w[0]).join('');
  return (
    <section className="cc-panel cc-patient" aria-label={`Patient: ${name}`}>
      <div className="cc-patient-id"><span className="cc-avatar" aria-hidden>{initials}</span><div><h3>{name}</h3><span className="cc-caption">{details}</span></div></div>
      <div>{tags.map((t) => <span className="cc-tag" key={t}>{t}</span>)}</div>
      <dl className="cc-facts">{facts.map((f) => <div key={f.label}><dt className="cc-label">{f.label}</dt><dd>{f.value}<span className="cc-caption">{f.when}</span></dd></div>)}</dl>
    </section>
  );
}

const clock = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;

/** Times the visit. It does not record audio, and says so. Return false from onEnd to keep the visit open. */
export function VisitCard({ startAt = 0, pausable = true, onEnd }: { startAt?: number; pausable?: boolean; onEnd?: (seconds: number) => void | boolean | Promise<void | boolean> }) {
  const [seconds, setSeconds] = useState(startAt);
  const [state, setState] = useState<'running' | 'paused' | 'ended'>('running');
  useEffect(() => {
    if (state !== 'running') return;
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [state]);
  const paused = state === 'paused';
  return (
    <section className="cc-visit" aria-label="Current visit">
      <span className="cc-label" role="status">{{ running: 'Visit in progress', paused: 'Visit paused', ended: 'Visit ended' }[state]}</span>
      <span className="cc-visit-time" role="timer">{clock(seconds)}</span>
      <span className="cc-caption">Timer only, no audio is recorded</span>
      {state !== 'ended' && <>
        {pausable && <Button color="white" c="ink.9" leftSection={paused ? <IconPlayerPlay size={16} /> : <IconPlayerPause size={16} />} onClick={() => setState(paused ? 'running' : 'paused')}>{paused ? 'Resume' : 'Pause'}</Button>}
        <Button color="var(--cc-end-action)" leftSection={<IconPlayerStop size={16} />} onClick={async () => { if ((await onEnd?.(seconds)) !== false) setState('ended'); }}>End visit</Button>
      </>}
    </section>
  );
}

export function QuickAction({ icon: I, label, count, onClick }: { icon: Icon; label: string; count?: number; onClick: () => void }) {
  return <button type="button" className="cc-action" onClick={onClick}><I stroke={1.8} aria-hidden />{label}{count !== undefined && <span className="cc-action-count">{count}</span>}</button>;
}
