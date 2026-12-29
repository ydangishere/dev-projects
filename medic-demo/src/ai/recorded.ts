import type { Finding, SourceRecord } from '../components/aiReview';
import { fmtDate } from '../data/dates';
import type { Chart } from '../data/chart';
import { sourcesOf } from '../data/chart';
import recordings from './recorded.json';

/** Real model output saved ahead of time, for the online demo, which has no model. Created by scripts/record-ai.mjs. */
export interface Recording { patient: string; reason: string; model: string; recordedOn: string; seconds: number; input: string[]; findings: Finding[] }
export interface Replay { findings: Finding[]; sources: SourceRecord[]; added: SourceRecord[]; model: string; recordedOn: string }

export const inputOf = (sources: SourceRecord[]) => sources.map((s) => `${s.id} | ${s.excerpt}`);

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** The year of the last such month up to the record's date: "since October" in a note from February means last year. */
const yearOf = (month: number, s: SourceRecord) => { const d = new Date(s.date); return d.getFullYear() - (month > d.getMonth() ? 1 : 0); };

/** The demo's dates move with today, so a date in a finding is stored as a pointer to the record it came from. A date that fits no cited record is a model error and stays as written. */
export function freezeDates({ text, sourceIds }: Finding, sources: SourceRecord[]): string {
  const cited = (test: (s: SourceRecord) => boolean) => sources.findIndex((s) => sourceIds.includes(s.id) && test(s));
  return sources.reduce((t, s, i) => t.replaceAll(new RegExp(`(?<!\\d)${s.date}(?!\\d)`, 'g'), `{{${i}}}`), text)
    .replace(new RegExp(`\\b(${MONTHS.join('|')}) (20\\d\\d)\\b`, 'g'), (whole, name: string, year: string) => {
      const m = MONTHS.indexOf(name);
      const own = cited((s) => new Date(s.date).getMonth() === m && new Date(s.date).getFullYear() === Number(year));
      if (own >= 0) return `{{${own}:month}}`;
      const told = cited((s) => s.excerpt.includes(name) && yearOf(m, s) === Number(year));
      return told >= 0 ? `${name}{{${told}:${m}}}` : whole;
    });
}
export const thawDates = (text: string, sources: SourceRecord[]) => text.replace(/\{\{(\d+)(?::(\w+))?\}\}/g, (_, i: string, form?: string) => {
  const s = sources[Number(i)], d = new Date(s.date);
  return !form ? s.date : form === 'month' ? `${MONTHS[d.getMonth()]} ${d.getFullYear()}` : yearOf(Number(form), s) === d.getFullYear() ? ` ${d.getFullYear()}` : ''; // The note names no year, so none is added when it would differ from the note's own.
});

/** The built-in records only: they have ids like linh-bp-1, while records added during the demo get random ids. */
function builtIn(c: Chart): Chart {
  const own = <T extends { id?: string }>(list: T[]) => list.filter((x) => x.id?.startsWith(`${c.patient?.id}-`));
  return { ...c, conditions: own(c.conditions), allergies: own(c.allergies), medications: own(c.medications), observations: own(c.observations), notes: own(c.notes), messages: own(c.messages) };
}

/** Finds the saved output for this patient and visit reason. Nothing is returned when a record the model read has since changed. */
export function replay(c: Chart, reason: string, all = recordings as Recording[]): Replay | undefined {
  const read = sourcesOf(builtIn(c));
  const r = all.find((x) => x.patient === c.patient?.id && x.reason === reason);
  if (!r || JSON.stringify(r.input) !== JSON.stringify(inputOf(read))) return undefined;
  const current = sourcesOf(c), known = new Set(read.map((s) => s.id));
  const added = current.filter((s) => !known.has(s.id));
  return { findings: r.findings.map((f) => ({ ...f, text: thawDates(f.text, read) })), sources: [...read, ...added], added, model: r.model, recordedOn: fmtDate(r.recordedOn) };
}
