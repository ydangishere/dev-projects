/** Review rules for AI-drafted findings. Pure functions, so the safety rules can be tested without a UI. */
export type Certainty = 'documented' | 'limited' | 'conflicting' | 'unsupported' | 'mismatch' | 'advice';
export type Decision = 'pending' | 'accepted' | 'edited' | 'rejected';
export interface SourceRecord { id: string; kind: string; title: string; date: string; excerpt: string }
export interface Finding { id: string; text: string; certainty: Certainty; sourceIds: string[]; decision: Decision; original?: string }

const MONTH = /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)(?:uary|ruary|ch|il|e|y|ust|t|tember|ober|ember)?\b/g;
const facts = (text: string) => { const t = text.toLowerCase(); return [...(t.match(/\d+(?:[./]\d+)*/g) ?? []), ...[...t.matchAll(MONTH)].map((m) => m[1])]; };
/** Claims that something is absent, or normal. Both sound reassuring, so the cited record has to say so itself. */
const ABSENCE = /\b(?:no|not|without)\s+(?:any\s+)?(?:known|documented|recorded|documentation|evidence|mention|records?|reported)\b(?:\s+(?:allergy|allergies|history))?/g;
const NORMAL = /\bnormal\b|\bwithin (?:the )?(?:reference |target )?range\b/g;

/** Numbers, months and reassuring claims in the finding that none of its cited records contain. A small model can cite the right record and still copy it wrongly. */
export function unmatched(f: Finding, sources: SourceRecord[]): string[] {
  const known = new Set(sources.filter((s) => f.sourceIds.includes(s.id)).flatMap((s) => facts(`${s.title} ${s.date} ${s.excerpt}`)));
  const cited = sources.filter((s) => f.sourceIds.includes(s.id)).map((s) => s.excerpt.toLowerCase()).join(' ');
  const claim = f.text.toLowerCase();
  return [...new Set([
    ...facts(f.text).filter((n) => !known.has(n)),
    ...(claim.match(ABSENCE) ?? []).filter((x) => !cited.includes(x)),
    ...(cited.includes('reference range') ? [] : (claim.match(NORMAL) ?? [])),
  ])];
}
/** Wording that moves from reporting the record to advising on care. */
export const givesAdvice = (text: string) =>
  /\b(recommend(s|ed|ation)?|should|advis(e|ed|able)|suggest(s|ed|ing)?|consider(ing)?|indicat(es|ing|ive)|likely|probabl[ey]|needs? to|must|(increase|reduce|adjust|switch|discontinue) the (dose|medication|drug))\b/i.test(text);

/** The label shown is worked out from the evidence. What the model claims about its own certainty can only lower it, never raise it. */
export function certaintyOf(f: Finding, sources: SourceRecord[]): Certainty {
  if (!f.sourceIds.some((id) => sources.some((s) => s.id === id))) return 'unsupported';
  // The clinician's own wording is theirs to judge; the checks below are for text written by the model.
  if (f.decision === 'edited') return f.certainty;
  if (givesAdvice(f.text)) return 'advice';
  if (unmatched(f, sources).length) return 'mismatch';
  // Something only the patient has said is never shown as an established fact.
  if (f.certainty === 'documented' && sources.filter((s) => f.sourceIds.includes(s.id)).every((s) => s.kind === 'Patient message')) return 'limited';
  return f.certainty;
}
export const canAccept = (f: Finding, sources: SourceRecord[]) => !['unsupported', 'mismatch', 'advice'].includes(certaintyOf(f, sources));
export const isDone = (f: Finding) => f.decision !== 'pending';
export const allReviewed = (fs: Finding[]) => fs.length > 0 && fs.every(isDone);

export type Action =
  | { type: 'accept' | 'reject' | 'undo'; id: string }
  | { type: 'edit'; id: string; text: string };

export function review(findings: Finding[], action: Action, sources: SourceRecord[]): Finding[] {
  return findings.map((f) => {
    if (f.id !== action.id) return f;
    switch (action.type) {
      case 'accept':
        return canAccept(f, sources) ? { ...f, decision: 'accepted' } : f;
      case 'reject':
        return { ...f, decision: 'rejected' };
      case 'undo':
        return { ...f, text: f.original ?? f.text, original: undefined, decision: 'pending' };
      case 'edit': {
        const text = action.text.trim();
        if (!text || text === f.text) return f;
        return { ...f, text, original: f.original ?? f.text, decision: 'edited' };
      }
    }
  });
}

/** What may be written to the record: only reviewed, non-rejected findings, and only when nothing is pending. */
export function recordable(findings: Finding[]): Finding[] {
  return allReviewed(findings) ? findings.filter((f) => f.decision !== 'rejected') : [];
}
