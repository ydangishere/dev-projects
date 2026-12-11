"""Verify an existing checkpoint without rerunning QA, training or inference.

Only the new audit directory is written. Source files and held-out splits are
hashed as bytes. No automatic semantic approval is performed.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data')
PRIOR = ROOT / 'data/audit/semantic_context_qa/20261208T000357Z'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def main():
    started = datetime.now(timezone.utc)
    out = ROOT / 'data/audit/resume_checkpoint' / started.strftime('%Y%m%dT%H%M%SZ')
    prior = read(PRIOR / 'preservation_after.json')
    paths = {ROOT / name for name in prior['local']}
    for folder in ['data/audit/semantic_context_qa/20261208T000357Z',
                   'data/splits/dataset_v3', 'outputs/dxa-ft-v3',
                   'data/evaluation/validation_v3']:
        paths.update(p for p in (ROOT / folder).rglob('*') if p.is_file())
    local = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}
    source = {p.relative_to(SOURCE).as_posix(): sha(p)
              for p in sorted(SOURCE.rglob('*')) if p.is_file()}
    drift = {}
    for label, current in [('local', local), ('source', source)]:
        old = prior[label]
        names = old.keys() | current.keys() if label == 'source' else old.keys()
        drift[label] = [name for name in sorted(names) if old.get(name) != current.get(name)]
    manifest = read(ROOT / 'data/splits/dataset_v3/build_manifest.json')
    checks = {'v3_train_matches_build': local['data/splits/dataset_v3/train.jsonl'] == manifest['train_sha256']}
    for split in ['validation', 'test']:
        expected = manifest['held_out_hashes'][split]
        checks[split + '_v3_matches_build'] = local[f'data/splits/dataset_v3/{split}.jsonl'] == expected
        checks[split + '_original_matches_build'] = sha(ROOT / f'data/splits/stage_7_4_2/{split}.jsonl') == expected
    scores = read(ROOT / 'data/evaluation/validation_v3/semantic_scores.json')
    checks['six_stored_scores'] = len(scores['records']) == scores['total'] == 6
    checks['stored_metrics_consistent'] = (
        sum(bool(r['correct']) for r in scores['records']) == scores['correct'] == 0
        and sum(bool(r['serious_hallucination']) for r in scores['records']) == scores['serious_hallucination_records'] == 4
        and sum(bool(r['broken_or_off_topic']) for r in scores['records']) == scores['broken_or_off_topic_records'] == 1)
    evidence = read(PRIOR / 'validation_source_evidence.json')
    for row in evidence['records']:
        if row['case_id'] in ['C59', 'C77']:
            p = Path(row['source_path']).resolve()
            if not p.is_relative_to(SOURCE.resolve()):
                raise ValueError('Source path outside permitted directory')
            checks[row['case_id'] + '_source_matches_evaluation'] = sha(p) == row['source_sha256']
    previous_end = datetime.fromisoformat(read(PRIOR / 'session_summary.json')['ended_at_utc']).timestamp()
    recent = []
    for folder in ['agent', 'data/audit', 'data/curated', 'data/evaluation']:
        for p in (ROOT / folder).rglob('*'):
            if p.is_file() and p.suffix in ['.md', '.json', '.jsonl', '.csv'] and 'logs' not in p.parts:
                if p.stat().st_mtime > previous_end:
                    recent.append(p.relative_to(ROOT).as_posix())
    out.mkdir(parents=True, exist_ok=False)
    save(out / 'preservation_before.json', {'local': local, 'source': source})
    result = {'started_at_utc': started.isoformat(), 'ended_at_utc': datetime.now(timezone.utc).isoformat(),
              'prior_checkpoint_drift': drift, 'checks': checks,
              'protected_local_files': len(local), 'original_source_files': len(source),
              'files_newer_than_previous_session': sorted(recent),
              'new_technical_decisions_automatically_approved': False,
              'test_content_decoded': False, 'training_or_inference_executed': False,
              'stage_8_started': False}
    save(out / 'checkpoint_verification.json', result)
    print(json.dumps({'output': out.relative_to(ROOT).as_posix(), **result}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
