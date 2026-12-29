# Design guide

## Visual language

| Element | Choice |
|---|---|
| Colors | Pink `#FF0283`, ink `#14142B`, lavender `#8F9AFF`, body `#776E91`, lines `#DCDDEB` and `#EFF0F6`, canvas `#F7F7FC` |
| Type | Be Vietnam Pro for headings and text, Inter for figures |
| Scale | Headlines 34 px, body 14 px, so one patient fits on one screen |
| Shape | Pill buttons, 20 px card corners |
| Signature details | Two-tone headline, uppercase label between two lines, white check on a lavender circle, pale lavender gradient, soft violet shadow |
| App frame | Ink header with an outlined pill on the current page, white surface, uppercase measure labels, one ink card for the live visit, square quick-action tiles |

## Decisions
1. **Legibility and patient safety come before brand color.**
2. **Ink acts, lavender marks, pink links.** Pink appears in the mark, in links and source citations, and on End visit. It never signals an alert.
3. **Colored text uses deeper steps.** `#FF0283` and `#8F9AFF` are too faint as text, so links use `#D1006B` and emphasis uses `#6F7BF0` at 24 px and up.
4. **Be Vietnam Pro and Inter.** Both are open fonts and support Vietnamese.
5. **A dashed edge means unconfirmed.** It is reserved for AI content no clinician has confirmed.
6. **Own name and mark.** Care Concept is a placeholder name.

## Usage rules
- One ink button per view.
- Status always has icon, word and color. Status colors never appear as chart lines.
- A clinical value always shows its unit and date. "No result" is written out, never left blank or shown as zero.
- Charts: up to three series sharing one unit, targets named, table view always available.
- Alerts state the finding. They do not recommend treatment.
- Text is never smaller than 12 px. Touch targets are 44 px on touch screens for buttons, inputs, menu items, sources and sortable headers.

## AI content
- The last three labels are worked out in code and block Accept. The clinician can still open the source, correct the text or reject it.
- Certainty labels: Documented, Limited evidence, Sources disagree, No source found, Does not match source, Goes beyond the record. No percentages.
- "No source found" is computed from the citations, whatever the model claims. Such a finding cannot be accepted as written.
- Confirmation unlocks only when every finding is accepted, corrected or rejected.
- Rejected findings are not saved. Corrections stay visible after confirmation.
- State the origin of the draft on the panel, including when it is simulated.

A citation shows where a claim came from. It does not prove the claim matches the source, so the clinician still checks it.
