"""Read-only source follow-up for the nine blocked QA cases; never releases data.

Collection and packaging are integrity checks, not automatic technical approval.
All writes are confined to a new DXA-FT audit directory. External sources are
opened only for reading. Held-out files are hashed as opaque bytes only.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data').resolve()
PRIOR = ROOT / 'data/audit/final_dataset_qa/20261207T144116Z'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def snapshot(paths, root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)}


def collect(out):
    out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    old = read(PRIOR / 'preservation_before.json')
    protected = {ROOT / p for p in old['files']}
    protected.update(p for p in PRIOR.iterdir() if p.is_file())
    protected.update(ROOT / p for p in ['agent/AUTONOMOUS_RULES.md', 'agent/QUALITY_GATE.md'])
    before = snapshot(protected, ROOT)
    drift = [p for p, v in old['files'].items() if before[p] != v['sha256']]
    source_paths = [p for p in SOURCE.rglob('*') if p.is_file()]
    source_before = snapshot(source_paths, SOURCE)
    save(out / 'preservation_before.json', {'started_at_utc': started, 'local': before,
         'source': source_before, 'prior_checkpoint_drift': drift,
         'test_policy': 'opaque byte hashes only; no held-out content loaded'})
    unresolved = read(PRIOR / 'unresolved_cases.json')
    candidates = {r['case_id']: r for r in read(ROOT / 'data/audit/stage_7_9_4_2/cleaning_review_v3_round3.json')}
    knowledge = {}
    for name in ['knowledge.json', 'knowledge_batch2.json', 'knowledge_youtube_update.json', 'knowledge_expert.json']:
        for row in read(SOURCE / name)['cases']:
            knowledge.setdefault(row['id'], []).append({'path': name, 'record': row})
    notes = read(SOURCE / 'youtube_source_notes.json')['videos']
    refinements = read(SOURCE / 'staging/youtube/case_refinements.json')
    annotations = read(SOURCE / 'staging/youtube/source_annotations.json')
    records = []
    transcript_dir = out / 'original_transcripts'
    transcript_dir.mkdir()
    copied = set()
    for case in unresolved:
        cid, vid = case['case_id'], case['video_id']
        path = SOURCE / 'clean' / f'{vid}.txt'
        text = path.read_text(encoding='utf-8-sig')
        if vid not in copied:
            (transcript_dir / path.name).write_bytes(path.read_bytes())
            copied.add(vid)
        embedded = '\n'.join(candidates[cid]['source_evidence'])
        row = {'case_id': cid, 'video_id': vid, 'prior_finding': case['finding'],
               'prior_owner_action': case['owner_action'], 'source_path': str(path),
               'source_sha256': digest(path), 'clean_equals_embedded_stripped': text.strip() == embedded.strip(),
               'prior_quotes_present_in_original': all(q in text for g in case['evidence_groups'] for q in g['exact_source_quotes']),
               'knowledge_records': knowledge.get(cid, []), 'source_notes': notes.get(vid),
               'case_refinement': refinements.get(cid), 'source_annotation': annotations.get(vid)}
        staged = SOURCE / 'staging/youtube/clean' / f'{vid}.txt'
        row['staged_clean_exists'] = staged.is_file()
        if staged.is_file():
            row['staged_equals_clean_bytes'] = staged.read_bytes() == path.read_bytes()
        for folder in ['raw', 'extracted', 'extraction_failures']:
            p = SOURCE / 'staging/youtube' / folder / f'{vid}.json'
            row[folder] = {'path': str(p), 'sha256': digest(p), 'data': read(p)} if p.is_file() else None
        records.append(row)
    media = [p.relative_to(SOURCE).as_posix() for p in source_paths if p.suffix.lower() in {'.mp4', '.webm', '.wav', '.mp3', '.png', '.jpg', '.jpeg', '.pdf'}]
    save(out / 'source_evidence.json', {'records': records, 'media_inventory': media,
         'expert_case_ids': [r['id'] for r in read(SOURCE / 'knowledge_expert.json')['cases']],
         'expert_history': [json.loads(line) for line in (SOURCE / 'knowledge_expert_history.jsonl').read_text(encoding='utf-8-sig').splitlines() if line.strip()],
         'release_authorized': False})
    print(json.dumps({'output': str(out), 'records': len(records), 'unique_transcripts': len(copied),
          'local_protected_files': len(before), 'source_files': len(source_before), 'prior_checkpoint_drift': drift,
          'comparisons': [{k: r.get(k) for k in ['case_id', 'clean_equals_embedded_stripped', 'prior_quotes_present_in_original', 'staged_equals_clean_bytes']} for r in records],
          'media_inventory': media}, indent=2))


def finalize(out):
    before = read(out / 'preservation_before.json')
    evidence = read(out / 'source_evidence.json')
    decisions = read(out / 'source_review_decisions.json')
    expected = {r['case_id'] for r in evidence['records']}
    assert set(decisions) == expected and len(expected) == 9, 'Expected exactly nine explicit reviews'
    errors = list(before['prior_checkpoint_drift'])
    for cid, decision in decisions.items():
        assert decision['status'] == 'OWNER_REVIEW_REQUIRED', 'This follow-up packager cannot authorize release'
        assert decision['finding'] and decision['owner_action'] and decision['evidence'], cid
    # Keep recoverable wording fixes separate from technical acceptance.
    prior_candidates = read(PRIOR / 'reviewed_candidates_NOT_RELEASED.json')
    partial_edits = []
    for row in prior_candidates['records']:
        for edit in decisions.get(row['case_id'], {}).get('partial_edits', []):
            assert row['case_id'] not in {'T01', 'T02'}
            assert edit['field'] == 'revised_question', 'Technical answer edits require a new semantic QA workflow'
            assert row[edit['field']] == edit['before'], 'Partial-edit baseline mismatch'
            row[edit['field']] = edit['after']
            partial_edits.append({'case_id': row['case_id'], **edit})
    assert prior_candidates['release_authorized'] is False
    evidence_by_id = {r['case_id']: r for r in evidence['records']}
    for cid, decision in decisions.items():
        row = evidence_by_id[cid]
        source_text = (out / 'original_transcripts' / f"{row['video_id']}.txt").read_text(encoding='utf-8-sig')
        decision['exact_clean_quotes'] = []
        for timestamp in decision['clean_timestamps']:
            matches = [line for line in source_text.splitlines() if line.startswith(f'[{timestamp}] ')]
            assert matches, f'{cid}: missing clean timestamp {timestamp}'
            decision['exact_clean_quotes'].extend(matches)
        decision['raw_caption_windows'] = []
        for start, end in decision.get('raw_windows', []):
            segments = [s for s in row['raw']['data']['segments'] if start <= s['start'] <= end]
            assert segments, f'{cid}: empty raw-caption window'
            decision['raw_caption_windows'].append({'start': start, 'end': end, 'segments': segments})
    audit_copy = out / 'reviewed_candidates_NOT_RELEASED.json'
    if audit_copy.exists():
        assert read(audit_copy) == prior_candidates, 'Existing audit copy differs; refusing overwrite'
    else:
        save(audit_copy, prior_candidates)
    local_after = snapshot([ROOT / p for p in before['local']], ROOT)
    source_after = snapshot([p for p in SOURCE.rglob('*') if p.is_file()], SOURCE)
    for label, previous, current in [('local', before['local'], local_after), ('source', before['source'], source_after)]:
        for p in previous.keys() | current.keys():
            if previous.get(p) != current.get(p):
                errors.append(f'{label} file changed/added/removed: {p}')
    save(out / 'preservation_after.json', {'local': local_after, 'source': source_after, 'errors': errors})
    ended = datetime.now(timezone.utc)
    summary = {'project': 'DXA-FT', 'agent': 'Codex', 'stage': '7.9.4.2 / Final Dataset QA',
        'task': 'Original-source remediation follow-up for nine blocked cases',
        'execution_status': 'FAIL' if errors else 'PASS', 'quality_status': 'FAIL - OWNER REVIEW REQUIRED',
        'agent_status': 'STOPPED AT QUALITY GATE', 'processed_records': 9, 'completed_source_reviews': 9,
        'newly_resolved_records': 0, 'unresolved_records': 9, 'unresolved_case_ids': sorted(expected),
        'partial_wording_corrections': partial_edits,
        'prior_reviewed_records_carried_forward': 31, 'prior_owner_confirmations_preserved': ['T01', 'T02'],
        'execution_errors': errors, 'local_files_verified': len(local_after), 'source_files_verified': len(source_after),
        'started_at_utc': before['started_at_utc'], 'ended_at_utc': ended.isoformat(),
        'duration_seconds': round((ended - datetime.fromisoformat(before['started_at_utc'])).total_seconds(), 2),
        'duration_scope': 'From preservation snapshot; initial read-only discovery excluded',
        'remediation_cycles_this_session': 1, 'execution_retries': 1,
        'recovered_execution_errors': ['First packaging attempt rejected nonexistent C101 clean timestamp 413. Corrected to the actual source timestamp after inspection; validated citations before audit-copy creation; existing identical partial output preserved.'],
        'discovery_warning': 'RUN.lock read failed because the runner holds an exclusive lock; no unlock or bypass attempted; not required for source QA.',
        'source_scope': 'Original local knowledge, clean/staged/raw captions and metadata, read-only. No original video/audio reviewed. No remote retrieval.',
        'release_authorized': False, 'dataset_v3_built': False, 'training_started': False,
        'validation_used': False, 'held_out_test_used': False, 'paid_api_used': False, 'stage_8_started': False,
        'stop_reason': 'Original source inspection leaves nine ambiguous technical cases; QUALITY_GATE.md requires owner review. Raw captions and provisional/machine review flags do not supply missing technical evidence.',
        'next_action': 'Owner/qualified reviewer supplies precise approved QA and supporting video/equipment evidence for all nine cases; then apply decisions and rerun Final Dataset QA before V3.'}
    save(out / 'qa_followup_results.json', {'summary': summary, 'records': decisions})
    packet = ['# Original-source follow-up: owner review required', '',
        'Nine source reviews completed; zero full technical resolutions. Prior 31 reviewed records are carried forward, not reviewed again. No dataset release.', '',
        'AI review is not independent expert verification. Exact original clean transcripts and raw-caption evidence are saved alongside this packet. Caption provenance alone does not establish technical correctness.']
    for cid, d in decisions.items():
        packet += ['', f'## {cid}', '', d['finding'], '', 'Evidence: ' + d['evidence'], '', 'Owner action: ' + d['owner_action']]
        for edit in d.get('partial_edits', []):
            packet += ['', 'Applied in unreleased audit copy only: ' + json.dumps(edit, ensure_ascii=False)]
        packet += ['', 'Exact original clean-transcript passages:', ''] + ['> ' + q for q in d['exact_clean_quotes']]
    (out / 'owner_review_packet.md').open('x', encoding='utf-8').write('\n'.join(packet) + '\n')
    report = '\n'.join(['========== FINAL EXECUTION REPORT ==========',
        'Project: DXA-FT', 'Agent: Codex', f"Stage: {summary['stage']}", f"Task: {summary['task']}",
        f"Execution status: {summary['execution_status']}", f"Quality status: {summary['quality_status']}",
        'Agent status: STOPPED AT QUALITY GATE', 'Processed records: 9/9 remaining cases; 7 unique source transcripts',
        'Completed records: 9 source reviews; 0 full technical resolutions; prior 31 reviewed records retained',
        f'Partial corrections: {len(partial_edits)} wording correction in unreleased audit copy; technical status unchanged',
        'Unresolved records: ' + ', '.join(sorted(expected)),
        f'Errors: {len(errors)} execution/integrity errors. Discovery warning: RUN.lock held exclusively; no bypass attempted.',
        'Recovered error: first packaging attempt rejected an incorrect C101 timestamp; corrected against source and retried once. No evidence check was disabled.',
        'Blockers: unidentified parts/measurement references, gas fitting and safety scope, welding process context, cam/compression measurement, torque specification/calibration, wiring endpoints.',
        'Stop reason: ' + summary['stop_reason'], f"Duration: {summary['duration_seconds']} seconds from snapshot; initial discovery excluded",
        f'Preservation: {len(local_after)} local protected files and {len(source_after)} original-source files compared; errors={len(errors)}',
        f'Output: {out.relative_to(ROOT).as_posix()}',
        'Output files: source_evidence.json; original_transcripts/; source_review_decisions.json; qa_followup_results.json; reviewed_candidates_NOT_RELEASED.json; owner_review_packet.md; preservation_before.json; preservation_after.json; stage_execution_report.md; final_execution_report.txt',
        'Limits: no expert approval inferred; no Dataset V3, training, validation, held-out testing, paid API or Stage 8.',
        'Next action: ' + summary['next_action'], '============================================', ''])
    (out / 'final_execution_report.txt').open('x', encoding='utf-8').write(report)
    (out / 'stage_execution_report.md').open('x', encoding='utf-8').write(report + '\n' + '\n'.join(packet) + '\n')
    print(report)
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['collect', 'finalize'])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    assert output.is_relative_to(ROOT / 'data/audit/original_source_qa'), 'Output must be a new source-QA audit directory'
    (collect if args.mode == 'collect' else finalize)(output)
