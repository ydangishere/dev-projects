"""Restore inherited caption event timestamps and reviewed case markers to metadata.

No text changes, no source mutations, no protected source reads.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import DEFAULT_RELEASE, read_json, load_lines, write_json

release = DEFAULT_RELEASE
if (release / 'index').exists():
    raise RuntimeError('Historical pre-index enrichment only; current builds inherit timestamps during ingest')
manifest = read_json(release / 'retention_manifest.json')
files = {r['source_id']: r for r in manifest['files']}
blocked = set(manifest['excluded_source_groups'])
rows = load_lines(release / 'chunks.jsonl')
cache = {}
case_stamps = {}
for row in rows:
    if row.get('case_id') and row['source_id'].startswith('dana/knowledge') and row['timestamps']:
        case_stamps.setdefault(row['case_id'], row['timestamps'])
count = 0
for row in rows:
    if row['kind'] == 'reviewed_qa':
        row['timestamps'] = case_stamps.get(row['case_id'], [])
        row['timestamp_scope'] = 'original_case_marker_not_precise_claim_span' if row['timestamps'] else 'not_available'
    if row['source_id'].endswith('.json3'):
        assert row.get('video_id') not in blocked and not any(v in row['source_id'] for v in blocked)
        parts = row['pointer'].strip('/').split('/')
        if len(parts) >= 2 and parts[0] == 'events':
            if row['source_id'] not in cache:
                cache[row['source_id']] = read_json(release / files[row['source_id']]['archive'])
            event = cache[row['source_id']]['events'][int(parts[1])]
            stamp = {k: event[k] for k in ['tStartMs', 'dDurationMs'] if k in event}
            row['timestamps'] = [stamp] if stamp else []
            count += bool(stamp)
with (release / 'chunks.jsonl').open('w', encoding='utf-8') as stream:
    for row in rows:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
write_json(release / 'timestamp_enrichment.json', {'caption_chunks_with_event_timestamps': count,
    'reviewed_qa_with_original_markers': sum(bool(r['timestamps']) for r in rows if r['kind']=='reviewed_qa'),
    'text_changed': False, 'protected_sources_read': False})
print(json.dumps({'caption_timestamps': count}))
