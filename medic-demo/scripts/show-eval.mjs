// Prints the last AI evaluation in readable form.
import { readFileSync } from 'node:fs';
const { summary, rows } = JSON.parse(readFileSync(process.argv[2] ?? 'artifacts/ai-evaluation.json', 'utf8'));
console.log(summary);
for (const r of rows) console.log(`\n${r.patient}, ${r.seconds} s, missed: ${r.missed.join(', ') || 'none'}\n` + r.output.map((o) => `  [${o.certainty}] ${o.text} (${o.sources.length} sources)${o.unmatched.length ? ` NOT IN SOURCE: ${o.unmatched}` : ''}`).join('\n'));
