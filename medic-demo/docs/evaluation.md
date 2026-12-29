# Evaluation

Measured on 29 December 2026 on one Windows 11 PC (RTX 3060, 8 GB) with synthetic records. These are demo results. They say nothing about clinical outcomes.

## AI summary, `qwen3:8b` on Ollama
`npm run eval:ai` drafts a summary for each patient and compares it with expectations written by hand in `eval/gold.ts`.

| Measure | 8 demo patients | 3 held-out patients |
|---|---|---|
| Drafts that failed | 0 | 0 |
| Median time, slowest | 6.8 s, 9.1 s | 6.1 s, 6.9 s |
| Findings with a real citation | 38 of 38 | 14 of 14 |
| Findings whose numbers and claims match the cited record | 34 of 38 | 13 of 14 |
| Findings blocked by the checks | 4 | 1 |
| Expected key facts present | 25 of 28 | 6 of 7 |
| Medication contradictions reported | 2 of 2 | 1 of 2 |
| False contradictions | 0 | 0 |
| Findings giving advice | 0 | 0 |

The prompt and checks were adjusted using the 8 demo patients, so that column is optimistic. The held-out patients were written before their first run and nothing was changed after seeing their result. Three patients is a very small sample.
One expected pattern (family history) was widened after the first run because it rejected a correct sentence.

### What went wrong and what changed
| Seen during testing | Response |
|---|---|
| Wrong date with the right citation: "8 Aug" for 12 Aug | Every number and month must appear in a cited record, or Accept is blocked |
| "No known allergies" for a patient allergic to ibuprofen | Claims of absence or normality must appear in the cited record |
| Medication contradictions missed, 0 of 2 | A separate yes or no question per medication. The finding quotes both records word for word |
| Record references copied into sentences | Removed before display |
| The check read "decreased" as the month Dec | Fixed, with a test |

### Errors the checks do not catch
Read by hand in the same run. All of these could be accepted by a hurried reader.
- "Budesonide was stopped on 24 Nov 2025": that is the date the record was made, not the date it was stopped.
- "Home readings since October": the note says October about metformin, not the readings.
- "Headaches decreased since starting propranolol": the note gives no such link.
- A patient taking apixaban once instead of twice a day was reported, but not flagged as a contradiction.

A matching number is not a correct sentence. The clinician's review is the safeguard, and the checks only reduce what reaches it.

Not used: retrieval, so Recall@K and Precision@K do not apply. Each record set is small enough to send whole.
Missing information is found by fixed rules in `src/data/chart.ts`, not by the model, and is covered by unit tests.

## Application
`npm run check:flow` performs the whole visit in Chrome. Latest numbers are in `artifacts/flow-measurements.json`.

| Measure | Result |
|---|---|
| Visit from calendar to completed, 1 scripted run | Completed, no console errors |
| Accessibility scan (axe, WCAG A and AA) | No violations on the scanned screens, desktop and tablet |
| Dashboard ready | 0.4 s on the production build, 0.9 to 1.8 s on the development server |
| Model unavailable | Falls back to copied records, labelled as simulated |

A scripted run is not a person. Its speed is not a time saving.

## Not measured yet
| Question | How to measure | Target to test |
|---|---|---|
| Time saved | 5 or more clinicians prepare for the same visits with and without the summary | 30% less preparation time |
| Task completion | Same sessions, tasks below, no help given | 90% |
| Follow-up rate | Share of visits that end with a task or appointment | Set after a baseline |
| Ease of use | System Usability Scale after the session | 75 or higher |
| Wrong findings accepted | Plant 2 wrong findings per summary | 0 accepted |

### Usability scenarios
Press "Reset demo" before each one.
1. Find who should be seen first, and say why.
2. Prepare for Linh Pham's visit. Say what is missing from the record.
3. Draft a summary for Grace Lim. Find the disagreement about her medication and open both sources.
4. Correct one finding, reject another, and add the rest to the note.
5. For Marcus Hale, try to record amoxicillin. Say what the warning means.
6. Finish a visit with a decision, a task and a follow-up appointment.
