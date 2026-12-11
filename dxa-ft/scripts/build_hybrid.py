"""Versioned lossless ingest. Never prints source bodies or reads test answers.

Every input file is archived by content hash. Protected source groups are routed
before semantic processing. Derived binary indexes are never deserialized.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, BOUNDARY, DEFAULT_RELEASE, read_json, write_json, sha, normalize

VIDEO = re.compile(r'^[A-Za-z0-9_-]{11}$')
CASE = re.compile(r'^(?:C|T)\d+$')
TEXT_EXT = {'.json', '.jsonl', '.json3', '.txt', '.csv', '.tsv'}


def partitions(text, limit=1400):
    """Lossless boundaries at paragraphs, timestamp lines, then sentences/space."""
    offset = 0
    while offset < len(text):
        end = min(offset + limit, len(text))
        if end < len(text):
            window = text[offset:end]
            cuts = [m.end() for m in re.finditer(r'\n|(?<=[.!?])\s+', window)]
            cuts = [n for n in cuts if n >= limit // 3]
            cut = cuts[-1] if cuts else window.rfind(' ')
            if cut > 0:
                end = offset + cut
        yield offset, end, text[offset:end]
        offset = end


class Builder:
    def __init__(self, source, out):
        self.source, self.out = source, out
        self.blocked = set(read_json(BOUNDARY / 'excluded_source_groups.json'))
        self.split = {r['case_id']: r for r in read_json(BOUNDARY / 'split_metadata_ONLY.json')}
        self.held_ids = {k for k, r in self.split.items() if r['split'] != 'train'}
        self.records, self.chunks, self.files = [], [], []
        self.case_variants = defaultdict(set)
        self.case_groups = {k: r['video_id'] for k, r in self.split.items()}
        # Read metadata fields only; never display mixed knowledge bodies.
        for p in source.glob('knowledge*.json'):
            obj = read_json(p)
            for r in obj.get('cases', []):
                if r.get('id') and r.get('video_id'):
                    self.case_groups[r['id']] = r['video_id']

    def group(self, obj, inherited):
        if not isinstance(obj, dict):
            return inherited
        cid = obj.get('case_id') or obj.get('id')
        vid = obj.get('video_id') or obj.get('videoId')
        if cid in self.held_ids:
            return self.split[cid]['video_id']
        if vid and isinstance(vid, str):
            return vid
        if cid in self.case_groups:
            return self.case_groups[cid]
        if isinstance(obj.get('case'), dict):
            return self.group(obj['case'], inherited)
        if isinstance(obj.get('metadata'), dict):
            return self.group(obj['metadata'], inherited)
        return inherited

    def add(self, value, file, pointer, group, kind='knowledge', status='unverified', extra=None):
        rid = hashlib.sha256((file['source_id'] + '#' + pointer).encode()).hexdigest()[:24]
        row = {'record_id': rid, 'source_id': file['source_id'], 'pointer': pointer,
               'source_sha256': file['sha256'], 'video_id': group, 'kind': kind,
               'status': status, 'chunk_ids': []}
        if group in self.blocked:
            row.update(route='protected_holdout', status='isolated_no_content_processing')
            self.records.append(row)
            return
        # Conservative content-reference guard catches linked held-out videos in
        # otherwise eligible records. Contents are not emitted or indexed.
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
        if any(v in text for v in self.blocked):
            row.update(route='protected_cross_reference', status='isolated_no_index')
            self.records.append(row)
            return
        row['route'] = 'semantic'
        row['text_characters'] = len(text)
        row['text_sha256'] = hashlib.sha256(text.encode()).hexdigest()
        cid = value.get('case_id', value.get('id')) if isinstance(value, dict) else None
        if cid and CASE.fullmatch(str(cid)):
            row['case_id'] = cid
            fields = {k: value[k] for k in ['symptom', 'cause', 'fix', 'question', 'answer'] if k in value}
            if fields:
                self.case_variants[cid].add(json.dumps(fields, ensure_ascii=False, sort_keys=True))
        timestamps = []
        if isinstance(value, dict):
            timestamps = [{k: value[k] for k in ['t', 'start', 'end', 'duration', 'timestamp', 'tStartMs', 'dDurationMs'] if k in value}]
            timestamps = [v for v in timestamps if v]
        metadata = {k: value[k] for k in ['system', 'parts', 'symptom', 'cause', 'fix', 'tools', 'vehicles',
                    'specs', 'warnings', 'status', 'reviewed', 'review_note', 'uncertainties', 'expert_reviewed']
                    if isinstance(value, dict) and k in value}
        for start, end, part in partitions(text):
            chunkid = f'{rid}:{start}'
            stamps = re.findall(r'\[(\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?)\]', part)
            chunk = {**row, 'chunk_id': chunkid, 'text': part, 'char_start': start, 'char_end': end,
                     'timestamps': timestamps or stamps, 'metadata': metadata,
                     'confidence': 'source_text_reviewed' if status == 'source_reviewed' else 'unverified',
                     'conflict_status': 'not_assessed', **(extra or {})}
            chunk.pop('chunk_ids', None)
            self.chunks.append(chunk)
            row['chunk_ids'].append(chunkid)
        if not text:
            row['status'] = 'empty_retained'
        self.records.append(row)

    def walk(self, obj, file, pointer='', group=None, inherited_timestamps=None):
        group = self.group(obj, group)
        if group in self.blocked:
            self.add(None, file, pointer, group)
            return
        own_timestamps = ({k: obj[k] for k in ['t', 'start', 'end', 'duration', 'timestamp', 'tStartMs', 'dDurationMs']
                           if k in obj} if isinstance(obj, dict) else {})
        timestamps = [own_timestamps] if own_timestamps else inherited_timestamps
        extra = {'timestamps': timestamps} if timestamps else None
        if isinstance(obj, dict):
            # Keep complete technical cases and timed transcript segments intact.
            if any(k in obj for k in ['symptom', 'question', 'cause', 'fix', 'answer']) or (
                    'text' in obj and any(k in obj for k in ['start', 't', 'offset'])):
                self.add(obj, file, pointer, group, extra=extra)
            else:
                for k, v in obj.items():
                    nextgroup = self.case_groups.get(k, k if VIDEO.fullmatch(k) else group)
                    self.walk(v, file, pointer + '/' + k.replace('~', '~0').replace('/', '~1'), nextgroup, timestamps)
                if not obj:
                    self.add(obj, file, pointer, group, extra=extra)
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                self.walk(value, file, pointer + '/' + str(i), group, timestamps)
            if not obj:
                self.add(obj, file, pointer, group, extra=extra)
        else:
            self.add(obj, file, pointer, group, extra=extra)

    def ingest(self, path, origin, base):
        rel = path.relative_to(base).as_posix()
        digest = sha(path)
        archive = self.out / 'archive' / digest
        if not archive.exists():
            shutil.copyfile(path, archive)
        file = {'source_id': origin + '/' + rel, 'original_path': str(path.resolve()),
                'sha256': digest, 'bytes': path.stat().st_size, 'archive': 'archive/' + digest,
                'route': 'semantic', 'record_count': 0}
        self.files.append(file)
        # Caption filenames use <video>.vi.json3; Path.stem alone misses their group.
        first_name = path.name.split('.')[0]
        group = first_name if VIDEO.fullmatch(first_name) else self.case_groups.get(path.stem)
        # No decoding of test/validation files, derived binary stores, or held-out transcripts.
        if path.name in {'test.jsonl', 'validation.jsonl'} or group in self.blocked or any(v in rel for v in self.blocked):
            file['route'] = 'protected_holdout'
            return
        if path.suffix not in TEXT_EXT:
            file['route'] = 'retained_binary_not_decoded'
            return
        start = len(self.records)
        try:
            if path.suffix in {'.json', '.json3'}:
                self.walk(read_json(path), file, group=group)
            elif path.suffix == '.jsonl':
                with path.open(encoding='utf-8-sig') as stream:
                    for i, line in enumerate(stream):
                        if line.strip():
                            self.walk(json.loads(line), file, str(i), group)
            elif path.suffix in {'.csv', '.tsv'}:
                with path.open(encoding='utf-8-sig', newline='') as stream:
                    for i, row in enumerate(csv.DictReader(stream, delimiter='\t' if path.suffix == '.tsv' else ',')):
                        self.walk(row, file, str(i), group)
            else:
                self.add(path.read_text(encoding='utf-8-sig'), file, '', group, kind='transcript')
        except (UnicodeError, json.JSONDecodeError, csv.Error) as exc:
            file['route'] = 'retained_parse_error'
            file['error_type'] = type(exc).__name__
        file['record_count'] = len(self.records) - start

    def run(self):
        if not self.out.is_relative_to(ROOT / 'data/hybrid'):
            raise ValueError('Release output must stay inside DXA-FT data/hybrid; sources are read-only')
        self.out.mkdir(parents=True, exist_ok=False)
        (self.out / 'archive').mkdir()
        baseline = {p.relative_to(ROOT).as_posix(): sha(p)
                    for folder in ['data/splits', 'data/qa', 'data/curated', 'data/source', 'configs']
                    for p in (ROOT / folder).rglob('*') if p.is_file()}
        write_json(self.out / 'preservation_before.json', baseline)
        for p in sorted(self.source.rglob('*')):
            if p.is_file():
                self.ingest(p, 'dana', self.source)
        for folder in ['data/source', 'data/qa', 'data/curated', 'data/splits']:
            for p in sorted((ROOT / folder).rglob('*')):
                if p.is_file():
                    # Answer-bearing mixed manifest: preserve opaque; use existing safe metadata.
                    if p.name == 'split_manifest.csv':
                        digest = sha(p)
                        if not (self.out / 'archive' / digest).exists():
                            shutil.copyfile(p, self.out / 'archive' / digest)
                        self.files.append({'source_id': 'dxa-ft/' + p.relative_to(ROOT).as_posix(),
                          'original_path': str(p), 'sha256': digest, 'bytes': p.stat().st_size,
                          'archive': 'archive/' + digest, 'route': 'protected_mixed_manifest', 'record_count': 0})
                    else:
                        self.ingest(p, 'dxa-ft', ROOT)
        trainpath = ROOT / 'data/splits/dataset_v5/train.jsonl'
        train = [json.loads(s) for s in trainpath.read_text(encoding='utf-8').splitlines() if s.strip()]
        oldgate = read_json(ROOT / 'data/splits/dataset_v5/build_manifest.json')
        assert sha(trainpath) == oldgate['train_sha256'] and oldgate['quality_status'] == 'PASS'
        # Reuse completed evidence review, never relabel unreviewed records as supported.
        sft = self.out / 'sft'
        sft.mkdir()
        shutil.copyfile(trainpath, sft / 'train.jsonl')
        for split in ['validation', 'test']:
            p = ROOT / f'data/splits/dataset_v5/{split}.jsonl'
            shutil.copyfile(p, sft / p.name)
            assert sha(sft / p.name) == oldgate['held_out_hashes'][split]
        refs = []
        for row in train:
            assert row['video_id'] not in self.blocked and row['case_id'] not in self.held_ids
            assert [m['role'] for m in row['messages']] == ['system', 'user', 'assistant']
            assert row['messages'][1]['content'] == row['question'] and row['messages'][2]['content'] == row['answer']
            file = {'source_id': 'reviewed_sft/' + row['case_id'], 'sha256': sha(trainpath)}
            source = ('dana/clean/' + row['video_id'] + '.txt') if row['video_id'] else 'dana/knowledge_expert.json'
            assert any(f['source_id'] == source for f in self.files)
            extra = {'question': row['question'], 'answer': row['answer'], 'case_id': row['case_id'],
                     'category': row['category'], 'evidence_source': source,
                     'evidence_source_sha256': next(f['sha256'] for f in self.files if f['source_id'] == source),
                     'review_provenance': oldgate['qa_report']}
            original_stamps = next((c['timestamps'] for c in self.chunks if c.get('case_id') == row['case_id']
                                   and c['source_id'].startswith('dana/knowledge') and c['timestamps']), [])
            extra['timestamps'] = original_stamps
            extra['timestamp_scope'] = 'original_case_marker_not_precise_claim_span' if original_stamps else 'not_available'
            self.add(row['question'] + '\n' + row['answer'], file, row['case_id'], row['video_id'],
                     kind='reviewed_qa', status='source_reviewed', extra=extra)
            refs.append({'case_id': row['case_id'], 'video_id': row['video_id'], 'source': source,
                         'review_report': oldgate['qa_report'], 'tokens': row['token_count']})
        conflict_ids = {cid for cid, variants in self.case_variants.items() if len(variants) > 1}
        for chunk in self.chunks:
            if chunk.get('case_id') in conflict_ids:
                chunk['conflict_status'] = 'multiple_revisions_require_review'
        with (self.out / 'chunks.jsonl').open('w', encoding='utf-8') as stream:
            for row in self.chunks:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        with (self.out / 'records.jsonl').open('w', encoding='utf-8') as stream:
            for row in self.records:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        write_json(self.out / 'retention_manifest.json', {'files': self.files, 'excluded_source_groups': sorted(self.blocked),
                  'policy': '100% source bytes retained; held-out content isolated; no deletion; index-only deduplication'})
        write_json(sft / 'provenance.json', refs)
        gate = {'status': 'PASS', 'records': len(train), 'unchanged_from_v5': True,
                'source_review': 'inherited completed source-text AI QA; not independent expert review',
                'max_tokens': max(r['token_count'] for r in train), 'train_sha256': sha(trainpath),
                'held_out_hashes': oldgate['held_out_hashes'], 'duplicates': len(train)-len({normalize(r['question']) for r in train}),
                'source_group_leakage': 0, 'new_training_run': False,
                'training_decision': 'Reuse existing adapter; identical reviewed dataset must not repeat V5 training.'}
        assert gate['max_tokens'] <= 512 and gate['duplicates'] == 0
        write_json(sft / 'gate.json', gate)
        preserved = all(sha(ROOT / p) == h for p, h in baseline.items())
        archived = all(sha(self.out / f['archive']) == f['sha256'] == sha(f['original_path']) for f in self.files)
        summary = {'source_files': len(self.files), 'dana_files': sum(f['source_id'].startswith('dana/') for f in self.files),
                   'retention_percent': 100.0 if archived else None, 'source_bytes': sum(f['bytes'] for f in self.files),
                   'file_routes': dict(Counter(f['route'] for f in self.files)), 'records': len(self.records),
                   'record_routes': dict(Counter(r['route'] for r in self.records)), 'semantic_chunks': len(self.chunks),
                   'sft_qa': len(train), 'potential_conflict_case_ids': sorted(conflict_ids),
                   'preservation_pass': preserved and archived, 'stage_8_started': False,
                   'retention_scope': 'DANA data recursively + DXA-FT original source/QA/curated/splits; prior audits/models untouched',
                   'searchable_coverage_is_not_retention': True}
        write_json(self.out / 'build_summary.json', summary)
        assert summary['preservation_pass']
        print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data'))
    parser.add_argument('--output', type=Path, default=DEFAULT_RELEASE)
    args = parser.parse_args()
    Builder(args.source.resolve(), args.output.resolve()).run()
