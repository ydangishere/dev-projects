import { describe, expect, it } from 'vitest';
import { allReviewed, certaintyOf, recordable, review } from '../src/components/aiReview';
import { contrast } from '../src/design/contrast';
import { color, series, status } from '../src/design/tokens';
import { findings, sources } from '../src/showcase/data';

describe('contrast', () => {
  const light = [color.canvas, color.surface, color.surfaceSunken, color.aiSurface, color.tintDeep];
  it.each(['text', 'textSecondary', 'textMuted', 'link'] as const)('%s is readable on every light surface', (k) => {
    for (const bg of light) expect(contrast(color[k], bg)).toBeGreaterThanOrEqual(4.5);
  });
  it('uppercase labels, lavender emphasis and End visit are readable', () => {
    for (const bg of [color.surface, color.tint, color.tintDeep]) {
      expect(contrast(color.eyebrow, bg)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(color.textEmphasis, bg)).toBeGreaterThanOrEqual(3);
    }
    expect(contrast('#FFFFFF', color.endAction)).toBeGreaterThanOrEqual(4.5);
  });
  it('chrome text is readable', () => {
    for (const fg of [color.textOnChrome, color.textMutedOnChrome]) expect(contrast(fg, color.chrome)).toBeGreaterThanOrEqual(4.5);
  });
  it.each(Object.entries(status))('%s status text is readable on its own fill', (_k, s) => {
    expect(contrast(s.fg, s.bg)).toBeGreaterThanOrEqual(4.5);
  });
  it('control borders, focus rings, AI edge and chart lines reach 3:1', () => {
    for (const c of [color.lineControl, color.focus, color.aiLine, ...series]) expect(contrast(c, color.surface)).toBeGreaterThanOrEqual(3);
    expect(contrast(color.aiLine, color.tintDeep)).toBeGreaterThanOrEqual(3);
    expect(contrast(color.focusOnChrome, color.chrome)).toBeGreaterThanOrEqual(3);
  });
});

describe('demo findings', () => {
  it('every number in a sourced finding appears in one of its cited records', () => {
    for (const f of findings.filter((x) => x.sourceIds.length)) {
      const cited = sources.filter((s) => f.sourceIds.includes(s.id)).map((s) => `${s.excerpt} ${s.date}`).join(' ');
      for (const n of f.text.match(/\d+(?:[./]\d+)*/g) ?? []) expect(cited, `${f.id}: ${n}`).toContain(n);
    }
  });
});

describe('AI review rules', () => {
  const act = (fs: typeof findings, type: 'accept' | 'reject' | 'undo', id: string) => review(fs, { type, id }, sources);
  it('labels an unsourced finding as unsupported even if the model called it documented', () => {
    expect(findings[3].certainty).toBe('documented');
    expect(certaintyOf(findings[3], sources)).toBe('unsupported');
    expect(certaintyOf({ ...findings[0], sourceIds: ['made-up-id'] }, sources)).toBe('unsupported');
  });
  it('refuses to accept an unsourced finding', () => expect(act(findings, 'accept', 'f4')[3].decision).toBe('pending'));
  it('saves nothing while any finding is pending', () => {
    const partial = act(findings, 'accept', 'f1');
    expect(allReviewed(partial)).toBe(false);
    expect(recordable(partial)).toEqual([]);
  });
  it('leaves rejected findings out of the record', () => {
    let fs = findings;
    for (const id of ['f1', 'f2', 'f3']) fs = act(fs, 'accept', id);
    fs = act(fs, 'reject', 'f4');
    expect(recordable(fs).map((f) => f.id)).toEqual(['f1', 'f2', 'f3']);
  });
  it('restores the AI wording when a correction is undone', () => {
    const edited = review(findings, { type: 'edit', id: 'f1', text: 'Corrected.' }, sources);
    expect(edited[0]).toMatchObject({ text: 'Corrected.', decision: 'edited' });
    expect(act(edited, 'undo', 'f1')[0]).toMatchObject({ text: findings[0].text, decision: 'pending' });
  });
  it('ignores an empty correction', () => expect(review(findings, { type: 'edit', id: 'f1', text: '  ' }, sources)[0].decision).toBe('pending'));
});
