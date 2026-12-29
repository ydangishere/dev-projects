import { Button, Drawer, Textarea } from '@mantine/core';
import { IconCheck, IconFileText, IconPencil, IconSparkles, IconX } from '@tabler/icons-react';
import { useState } from 'react';
import type { StatusTone } from '../design/tokens';
import { type Action, allReviewed, canAccept, type Certainty, certaintyOf, type Finding, isDone, recordable, review, type SourceRecord, unmatched } from './aiReview';
import { StatusBadge } from './ui';

const certaintyLabel: Record<Certainty, { tone: StatusTone; label: string }> = {
  documented: { tone: 'neutral', label: 'Documented' },
  limited: { tone: 'info', label: 'Limited evidence' },
  conflicting: { tone: 'warning', label: 'Sources disagree' },
  unsupported: { tone: 'critical', label: 'No source found' },
  mismatch: { tone: 'critical', label: 'Does not match source' },
  advice: { tone: 'critical', label: 'Goes beyond the record' },
};

export interface AiSummaryProps {
  findings: Finding[]; sources: SourceRecord[]; missing: string[]; clinician: string;
  /** Shown on the panel. State plainly when the output is simulated. */
  origin: string;
  /** Return false when saving failed; the draft then stays open. */
  onConfirm?: (accepted: Finding[]) => void | boolean | Promise<void | boolean>;
  /** Called on every decision, so the draft survives leaving the page. */
  onChange?: (findings: Finding[]) => void;
  initiallyConfirmed?: boolean;
}

export function AiSummary({ findings: initial, sources, missing, clinician, origin, onConfirm, onChange, initiallyConfirmed = false }: AiSummaryProps) {
  const [findings, setFindings] = useState(initial);
  const dispatch = (a: Action) => { const next = review(findings, a, sources); setFindings(next); onChange?.(next); };
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [open, setOpen] = useState<SourceRecord | null>(null);
  const [confirmed, setConfirmed] = useState(initiallyConfirmed);
  const [saving, setSaving] = useState(false);
  const confirm = async () => { setSaving(true); if ((await onConfirm?.(recordable(findings))) !== false) setConfirmed(true); setSaving(false); };
  const done = findings.filter(isDone).length;
  const ready = allReviewed(findings) && !editing;

  return (
    <section className="cc-ai" data-confirmed={confirmed || undefined} aria-label="AI-drafted summary">
      <header className="cc-ai-head">
        <span className="cc-ai-tag"><IconSparkles size={16} aria-hidden />{confirmed ? 'AI draft, clinician confirmed' : 'AI draft'}</span>
        <span className="cc-caption">{origin}</span>
      </header>

      <ol className="cc-findings">
        {findings.map((f) => {
          const c = certaintyLabel[certaintyOf(f, sources)];
          const isEditing = editing?.id === f.id;
          const wrong = certaintyOf(f, sources) === 'mismatch' ? unmatched(f, sources) : [];
          return (
            <li key={f.id} data-decision={f.decision}>
              {isEditing ? (
                <Textarea label="Correct this finding" autosize minRows={2} value={editing.text} data-autofocus autoFocus
                  onChange={(e) => setEditing({ id: f.id, text: e.currentTarget.value })} />
              ) : <p>{f.text}</p>}
              <div className="cc-finding-meta">
                <StatusBadge tone={c.tone}>{c.label}</StatusBadge>
                {f.sourceIds.map((id) => sources.find((s) => s.id === id)).filter((s) => s !== undefined).map((s) => (
                  <button type="button" key={s.id} className="cc-source" onClick={() => setOpen(s)}>
                    <IconFileText size={14} aria-hidden />{s.title}, {s.date}
                  </button>
                ))}
              </div>
              {!confirmed && wrong.length > 0 && f.decision === 'pending' && <p className="cc-caption">Not in the cited record: {wrong.join(', ')}. Open the source, then correct or reject.</p>}
              {confirmed ? f.decision !== 'accepted' && (
                <span className="cc-decision">{f.decision === 'edited' ? `Corrected by ${clinician}` : 'Rejected, not saved'}</span>
              ) : (
                <div className="cc-finding-actions">
                  {isEditing ? (
                    <>
                      <Button size="xs" disabled={!editing.text.trim()} onClick={() => { dispatch({ type: 'edit', ...editing }); setEditing(null); }}>Save correction</Button>
                      <Button size="xs" variant="subtle" onClick={() => setEditing(null)}>Cancel</Button>
                    </>
                  ) : f.decision === 'pending' ? (
                    <>
                      {canAccept(f, sources) && <Button size="xs" variant="default" leftSection={<IconCheck size={14} />} onClick={() => dispatch({ type: 'accept', id: f.id })}>Accept</Button>}
                      <Button size="xs" variant="subtle" leftSection={<IconPencil size={14} />} onClick={() => setEditing({ id: f.id, text: f.text })}>Correct</Button>
                      <Button size="xs" variant="subtle" leftSection={<IconX size={14} />} onClick={() => dispatch({ type: 'reject', id: f.id })}>Reject</Button>
                    </>
                  ) : (
                    <>
                      <span className="cc-decision">{{ accepted: 'Accepted', edited: 'Corrected by you', rejected: 'Rejected, will not be saved' }[f.decision]}</span>
                      <Button size="xs" variant="subtle" onClick={() => dispatch({ type: 'undo', id: f.id })}>Undo</Button>
                    </>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ol>

      {missing.length > 0 && <div className="cc-missing"><h4>Not found in the record</h4><ul>{missing.map((m) => <li key={m}>{m}</li>)}</ul></div>}

      <footer className="cc-ai-foot">
        <span role="status">{confirmed ? `Confirmed by ${clinician}. ${recordable(findings).length} findings saved to the note.` : `${done} of ${findings.length} findings reviewed`}</span>
        {!confirmed && <Button disabled={!ready} loading={saving} onClick={() => void confirm()}>Confirm and add to note</Button>}
      </footer>

      <Drawer opened={open !== null} onClose={() => setOpen(null)} position="right" title={open?.title} closeButtonProps={{ 'aria-label': 'Close source' }}>
        {open && <div className="cc-source-view"><span className="cc-caption">{open.kind}, {open.date}</span><blockquote>{open.excerpt}</blockquote><span className="cc-caption">Record {open.id}. Synthetic data.</span></div>}
      </Drawer>
    </section>
  );
}
