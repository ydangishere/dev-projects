import { notifications } from '@mantine/notifications';
import { MockClient } from '@medplum/mock';
import type { Practitioner, Resource } from '@medplum/fhirtypes';
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { Draft } from '../ai/summary';
import { type Of, type Records, toRecords, TYPES } from './chart';
import { isoDay } from './dates';
import { buildSeed, DOCTOR_ID } from './seed';

const KEY = 'care-concept-records-v1';

/** Medplum's client API over an in-memory FHIR store. Swap MockClient for MedplumClient to use a real server. */
async function open(seed: Resource[]) {
  const medplum = new MockClient({ seedDefaultData: false, cacheTime: 0 });
  for (const r of seed) await medplum.createResource(r);
  medplum.mock.setProfile(await medplum.readResource('Practitioner', DOCTOR_ID) as Practitioner as never);
  return medplum;
}
/** Saved records are reused for the same day only. The demo clinic needs a current "today", so a new day starts fresh. */
function saved(): Resource[] | undefined {
  try {
    const x = JSON.parse(localStorage.getItem(KEY) ?? 'null') as { day: string; all: Resource[] } | null;
    return x?.day === isoDay(new Date()) ? x.all : undefined;
  } catch { return undefined; }
}
const readAll = async (m: MockClient) => (await Promise.all(TYPES.map((t) => m.searchResources(t, '_count=1000', { cache: 'no-cache' })))).flat() as Resource[];

interface Store {
  medplum: MockClient; records: Records; doctor: Of<'Practitioner'>;
  /** Runs a change, reloads the records and saves them. Shows an error and returns undefined when it fails. */
  run: <T>(change: (m: MockClient) => Promise<T>, done?: string) => Promise<T | undefined>;
  reset: () => Promise<void>;
  drafts: Record<string, Draft & { key: string }>; setDraft: (encounterId: string, d: (Draft & { key: string }) | undefined) => void;
}
const Context = createContext<Store | null>(null);
export const useStore = () => { const s = useContext(Context); if (!s) throw new Error('useStore needs StoreProvider'); return s; };

let first: Promise<{ medplum: MockClient; all: Resource[] }> | undefined;
const load = async (seed: Resource[]) => { const medplum = await open(seed); return { medplum, all: await readAll(medplum) }; };

export function StoreProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<{ medplum: MockClient; records: Records } | null>(null);
  const [failed, setFailed] = useState(false);
  const [drafts, setDrafts] = useState<Store['drafts']>({});
  const queue = useRef(Promise.resolve());
  useEffect(() => {
    let live = true;
    const old = saved();
    first ??= old ? load(old).catch(() => load(buildSeed())) : load(buildSeed());
    first.then(({ medplum, all }) => { if (live) setState({ medplum, records: toRecords(all) }); }, (e) => { console.error(e); setFailed(true); });
    return () => { live = false; };
  }, []);

  const medplum = state?.medplum;
  const run = useCallback(<T,>(change: (m: MockClient) => Promise<T>, done?: string): Promise<T | undefined> => {
    // One change at a time, so two quick clicks cannot overwrite each other.
    const job = queue.current.then(async () => {
      if (!medplum) return undefined;
      try {
        const result = await change(medplum);
        const all = await readAll(medplum);
        setState({ medplum, records: toRecords(all) });
        try { localStorage.setItem(KEY, JSON.stringify({ day: isoDay(new Date()), all })); }
        catch { notifications.show({ title: 'Saved for this session only', message: 'The browser would not store the change.', color: 'orange' }); }
        if (done) notifications.show({ message: done, color: 'iris.6' });
        return result;
      } catch (e) {
        console.error(e);
        notifications.show({ title: 'The change was not saved', message: e instanceof Error ? e.message : 'Try again.', color: 'red', autoClose: 8000 });
        return undefined;
      }
    });
    queue.current = job.then(() => undefined);
    return job;
  }, [medplum]);
  const reset = useCallback(async () => {
    localStorage.removeItem(KEY);
    const next = await load(buildSeed());
    setDrafts({}); setState({ medplum: next.medplum, records: toRecords(next.all) });
    first = Promise.resolve(next);
  }, []);
  const setDraft = useCallback<Store['setDraft']>((id, d) => setDrafts((x) => { const { [id]: _, ...rest } = x; return d ? { ...rest, [id]: d } : rest; }), []);

  const value = useMemo(() => state && { ...state, doctor: state.records.Practitioner[0], run, reset, drafts, setDraft }, [state, run, reset, drafts, setDraft]);
  if (failed) return <p role="alert" style={{ padding: 32, color: '#fff' }}>The demo records could not be loaded. Clear this site’s data and reload.</p>;
  if (!value) return <p role="status" style={{ padding: 32, color: '#fff' }}>Loading demo records</p>;
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
