"""Add original source hashes to existing QA citations without re-embedding text."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, read_json, write_json, load_lines, sha

release = ROOT / 'data/hybrid/v1'  # Historical draft metadata repair only.
files = {f['source_id']: f for f in read_json(release / 'retention_manifest.json')['files']}
rows = load_lines(release / 'chunks.jsonl')
old_hash = sha(release / 'chunks.jsonl')
count = 0
for row in rows:
    if row['kind'] == 'reviewed_qa':
        row['evidence_source_sha256'] = files[row['evidence_source']]['sha256']
        count += 1
tmp = release / 'chunks.enriched.jsonl'
with tmp.open('w', encoding='utf-8') as stream:
    for row in rows:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
tmp.replace(release / 'chunks.jsonl')
config = read_json(release / 'index/config.json')
config['corpus_sha256'] = sha(release / 'chunks.jsonl')
write_json(release / 'index/config.json', config)
write_json(release / 'provenance_enrichment.json', {'records': count, 'previous_corpus_sha256': old_hash,
    'corpus_sha256': config['corpus_sha256'], 'text_changed': False, 'embeddings_rebuilt': False})
print(json.dumps({'reviewed_source_hashes_added': count}))
