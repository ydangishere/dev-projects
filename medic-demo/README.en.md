# medic-demo

[Tiếng Việt](README.md): step-by-step guide for doctors, how the AI is used, and security gaps for product designers.

A desktop-first web workspace for doctors, running entirely on one computer. It covers one visit from appointment to follow-up.

**[Open the live demo](https://ydangishere.github.io/dev-projects/medic-demo/)**. It replays real `qwen3:8b` output recorded for all 8 patients, labelled as recorded, and names any record added since. Run the app locally with Ollama to have the model write live.

**All patients are invented. This is a demo, not a medical device. Do not enter real patient data.**

## Foundation: design system and brand style guide
**This is the groundwork a product needs before screens are designed and built.** Every screen in this app is assembled from it.

[Open the combined PDF](artifacts/care-concept-design-system.pdf): brand, foundations, components, AI review and states. Usage rules are in [docs/design-guide.md](docs/design-guide.md).

## Run
Needs Node 22.18 or later. The AI summary also needs [Ollama](https://ollama.com) with `ollama pull qwen3:8b`. Without it, the app shows clearly labelled simulated output.

```bash
npm install
npm run dev          # http://127.0.0.1:5180
```

| Command | What it does |
|---|---|
| `npm test` | Unit tests: chart rules, AI checks, contrast, visit status changes |
| `npm run build` | Type check and production build |
| `npm run check:flow` | Full visit in Chrome with the real model. Needs the dev server. `-- --no-model` skips the model |
| `npm run check:ui` | Design system pages in Chrome. Needs the dev server |
| `npm run record:ai` | Records model output for the online demo. Needs Ollama. Run again after changing the prompt, model or demo patients |
| `npm run eval:ai` | Scores the model on 8 patients. Set `HELD_OUT=1` for the other 3 |
| `npm run export:pdf` | Design system as one PDF. Needs the dev server |

## Demo path
1. **Dashboard** `/`: the urgent patient is first. Open Appointments.
2. **Appointments**: select Linh Pham, start the visit.
3. **Consultation**: record allergies and blood pressure, choose Draft summary. Open a source, then accept, correct or reject each finding and confirm.
4. Write the assessment and plan, then sign.
5. **Treatment and follow-up**: add a decision, a medication record, a task and a follow-up appointment, then complete the visit.
6. The dashboard shows the visit as completed and lists the new task.

"Reset demo" restores the original data. Changes stay in this browser for the day; a new day starts with fresh data so the clinic always has a "today".
The design system is at `/brand`, `/foundations`, `/components`, `/ai-review` and `/states`.

## How it is built
| Path | Contents |
|---|---|
| `src/pages` | The five screens and the patient list |
| `src/data/seed.ts` | Synthetic patients as FHIR resources |
| `src/data/chart.ts` | Read-only rules: queue order, ranges, missing information, allergy matches, AI sources |
| `src/data/store.tsx` | Medplum client, saving, one change at a time |
| `src/ai/summary.ts` | Prompt, reply parsing, medication comparison, fallback |
| `src/ai/recorded.ts` | Replays recorded model output in the online demo |
| `src/components/aiReview.ts` | What may be accepted and saved |
| `src/medplum/encounter.ts` | Visit creation and status changes adapted from Medplum Provider |
| `src/design` | Tokens and theme |

Records go through Medplum's client API on `MockClient`, an in-memory FHIR server. The calls are the ones a Medplum server accepts, but moving to one also needs sign-in, access rules, server-side search and conflict handling.

A visit creates `Appointment`, `Encounter`, `Observation`, `QuestionnaireResponse` (the note), `ClinicalImpression` (reviewed findings), `Provenance` (model, reviewer, sources), `CarePlan`, `MedicationRequest`, `Task` and `Communication`.

## AI workflow
1. Code selects the records. Names, phone numbers and birth dates are left out.
2. The local model writes findings, each with references to records.
3. Code checks every finding. No source, a number or month missing from the source, an unsupported "none" or "normal", or advice: Accept is blocked.
4. The doctor reviews each finding. Confirm stays locked until all are done.
5. Only accepted and corrected findings are saved, with their sources and the reviewer.

The model never diagnoses, prescribes or fills in the note, decisions or medications. Results and known errors are in [docs/evaluation.md](docs/evaluation.md); design decisions are in [docs/design-guide.md](docs/design-guide.md).

## Limits
- The checks compare numbers and some phrases. They cannot tell whether a sentence is true.
- Allergy matching uses a short demo list, not a drug database.
- One doctor, one browser, no sign-in, no audit log beyond `Provenance`, no encryption.
- A signed note cannot be amended.
- English and light theme only. Not tested with clinicians or a screen reader.

## Credits
`src/medplum/encounter.ts` is adapted from [medplum-provider](https://github.com/medplum/medplum-provider) 5.3.1 (Apache-2.0); changes are listed in the file and the license is in `third_party/medplum`. The note follows the approach of [medplum-chart-demo](https://github.com/medplum/medplum-chart-demo), without copied code.
