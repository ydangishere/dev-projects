"""Read-only integrity audit and metadata handoff after an answer-exposure incident.

Never prints questions, answers, evidence, or transcript contents. Does not perform
semantic QA, dataset generation, training, or evaluation. Outputs are exclusive.
"""
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data')
PRIOR = ROOT / 'data/audit/resume_checkpoint/20261208T021612Z'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write('\n')


def main():
    start = perf_counter()
    now = datetime.now(timezone.utc)
    out = ROOT / 'data/audit/coverage_resume' / now.strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    old = read(PRIOR / 'preservation_after.json')
    local_paths = {ROOT / name for name in old['local']}
    for folder in ['data/splits', 'outputs', 'configs', 'data/evaluation',
                   'data/audit/resume_checkpoint/20261208T021612Z']:
        local_paths.update(p for p in (ROOT / folder).rglob('*') if p.is_file())
    before = {
        'local': {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(local_paths)},
        'source': {p.relative_to(SOURCE).as_posix(): sha(p)
                   for p in sorted(SOURCE.rglob('*')) if p.is_file()},
    }
    save(out / 'preservation_before.json', before)
    drift = {kind: [name for name, value in old[kind].items()
                    if before[kind].get(name) != value] for kind in ['local', 'source']}
    # Explicit allowlist: never persist the answer/evidence-bearing manifest rows.
    with (ROOT / 'data/splits/stage_6_3/split_manifest.csv').open(
            encoding='utf-8-sig', newline='') as handle:
        metadata = [{key: row.get(key, '') for key in
                     ['case_id', 'video_id', 'primary_category', 'split']}
                    for row in csv.DictReader(handle)]
    assert all(row['split'] in {'train', 'validation', 'test'} for row in metadata)
    save(out / 'split_metadata_ONLY.json', metadata)
    heldout_groups = sorted({row['video_id'] or 'EXPERT_SOURCE' for row in metadata
                             if row['split'] in {'validation', 'test'}})
    save(out / 'excluded_source_groups.json', heldout_groups)
    train = [json.loads(line) for line in
             (ROOT / 'data/splits/dataset_v5/train.jsonl').read_text(encoding='utf-8').splitlines()
             if line.strip()]
    manifest = read(ROOT / 'data/splits/dataset_v5/build_manifest.json')
    checks = {'v5_train_hash_matches_build': sha(ROOT / 'data/splits/dataset_v5/train.jsonl') == manifest['train_sha256'],
              'v5_count_matches_build': len(train) == manifest['records'],
              'training_source_separation': not any((r.get('video_id') or 'EXPERT_SOURCE') in heldout_groups for r in train)}
    for version in ['stage_7_4_2', 'dataset_v3', 'dataset_v4', 'dataset_v5']:
        for split in ['validation', 'test']:
            checks[f'{version}_{split}_preserved'] = (
                sha(ROOT / f'data/splits/{version}/{split}.jsonl') == manifest['held_out_hashes'][split])
    scores = read(ROOT / 'data/evaluation/validation_v5/dual_semantic_scores.json')
    aggregates = {}
    for view, values in scores['views'].items():
        aggregates[view] = {key: values[key] for key in
                            ['total', 'correct', 'serious_hallucination_records', 'broken_or_off_topic_records', 'quality_status']}
        checks[f'{view}_metrics_consistent'] = (
            len(values['records']) == values['total'] == 6
            and sum(bool(r['correct']) for r in values['records']) == values['correct']
            and sum(bool(r['serious_hallucination']) for r in values['records']) == values['serious_hallucination_records']
            and sum(bool(r['broken_or_off_topic']) for r in values['records']) == values['broken_or_off_topic_records'])
    inventory = [{'relative_path': name, 'sha256': digest,
                  'bytes': (SOURCE / name).stat().st_size}
                 for name, digest in before['source'].items()]
    save(out / 'source_file_inventory.json', inventory)
    after = {kind: {name: sha((ROOT if kind == 'local' else SOURCE) / name)
                    for name in mapping} for kind, mapping in before.items()}
    checks['session_preservation'] = before == after
    checks['prior_source_preservation'] = not drift['source']
    checks['prior_artifact_preservation'] = not [p for p in drift['local'] if p != 'agent/AUTONOMOUS_RULES.md']
    save(out / 'preservation_after.json', after)
    result = {
        'started_at_utc': now.isoformat(), 'checks': checks, 'prior_checkpoint_drift': drift,
        'protected_local_files': len(before['local']), 'source_files': len(before['source']),
        'split_counts': dict(Counter(r['split'] for r in metadata)),
        'excluded_source_groups': heldout_groups,
        'training_qa_before': len(train), 'training_qa_after': len(train),
        'category_distribution': dict(sorted(Counter(r['category'] for r in train).items())),
        'previous_validation_metrics_unchanged': aggregates,
        'semantic_coverage_before': None, 'semantic_coverage_after': None,
        'independent_concept_inventory_count': None,
        'new_candidate_records': 0, 'duplicate_count_new_candidate': None,
        'unsupported_claim_count_new_candidate': None,
        'source_group_leakage_v5_records': sum((r.get('video_id') or 'EXPERT_SOURCE') in heldout_groups for r in train),
        'test_split_files_decoded_by_this_script': False,
        'test_answers_exposed_earlier_in_session_via_manifest': True,
        'training_started': False, 'stage_8_started': False,
        'execution_status': 'PASS' if all(checks.values()) else 'FAIL',
        'quality_status': 'BLOCKED - HELD-OUT EXPOSURE; V5 QUALITY REMAINS FAIL',
        'duration_seconds_integrity_and_metadata_task': round(perf_counter() - start, 2),
    }
    save(out / 'checkpoint_verification.json', result)
    reason = ('An inspection command printed the answer-bearing split_manifest.csv, exposing held-out test answers '
              'to this session, contrary to AUTONOMOUS_RULES.md. No new candidate or training was produced. '
              'Semantic generation is stopped in this context to prevent influence from exposed answers. '
              'This context-isolation stop is the agent containment decision; the rules explicitly prohibit '
              'test-answer inspection but do not prescribe this recovery procedure. V6 training also requires '
              'explicit owner approval; Stage 8 remains prohibited.')
    next_action = ('Resume the newly authorized coverage audit in a fresh context using split_metadata_ONLY.json '
                   'and excluded_source_groups.json. Do not open the original answer-bearing manifest, test '
                   'files, mixed release exports or prior logs. Filter source groups before displaying source '
                   'content. Define the independent eligible concept inventory, review source-grounded '
                   'expansion, run QA, save a versioned candidate, and stop before V6 training/Stage 8.')
    report = '\n'.join([
        '========== FINAL EXECUTION REPORT ==========',
        'Project: DXA-FT', 'Agent: Codex',
        'Stage: Stage 7 / semantic knowledge coverage Phase 1 preflight',
        'Task: Resume verification, held-out exposure containment, metadata handoff',
        'Execution status: ' + result['execution_status'] + ' for integrity/metadata script; session inspection error recorded',
        'Quality status: ' + result['quality_status'],
        'Agent status: STOPPED BEFORE STAGE 8; NO V6 TRAINING',
        f"Processed: {len(metadata)} split metadata rows; {len(train)} V5 training rows; {len(before['local'])} protected local files; {len(before['source'])} source-file hashes",
        f"Completed: {sum(checks.values())}/{len(checks)} integrity checks; safe split metadata and source-file inventory",
        'Unresolved: Independent concept inventory, semantic coverage audit, expansion and candidate QA; existing six V5 validation failures',
        'Coverage before/after: NOT MEASURED; numerator/denominator not defined yet',
        'Knowledge concepts before/after: NOT MEASURED',
        f'QA count before/after: {len(train)}/{len(train)}; new candidate records: 0',
        'Category distribution: ' + json.dumps(result['category_distribution']),
        'Duplicate count: NOT RECHECKED; no candidate generated',
        f"Leakage count: {result['source_group_leakage_v5_records']} V5 source-group overlaps; test-answer exposure incident: 1",
        'Unsupported claims: NOT REASSESSED; existing V5 quality FAIL unchanged',
        'Errors: 1 held-out exposure incident; 1 recoverable nonexistent discovery path; rg no-match exit is not an execution failure',
        'Failure reason: Held-out test-answer text entered the active context during discovery',
        'Stop reason: ' + reason,
        f"Duration: {result['duration_seconds_integrity_and_metadata_task']} seconds for script; earlier discovery duration not instrumented",
        'Output: ' + out.relative_to(ROOT).as_posix(),
        'Next action: ' + next_action,
        '============================================',
    ])
    (out / 'final_execution_report.txt').write_text(report + '\n', encoding='utf-8')
    detail = ('# Stage execution report\n\n' + report + '\n\n'
              '## Authorization and checkpoint\n\n'
              'The latest SEMANTIC KNOWLEDGE COVERAGE directive authorizes a new expansion plan after V5. '
              'It supersedes the stale next-action statement requiring a new plan, but does not authorize V6 training. '
              'Completed V3-V5 QA/training/inference was not rerun. Existing 3/3 training remediation budget remains used.\n\n'
              '## Incident\n\n'
              'The PowerShell discovery command used Get-Content on data/splits/stage_6_3/split_manifest.csv '
              'without first selecting metadata columns. That file includes questions, answers and source excerpts '
              'for every split. Tool output exposed test material. It is incorrect to claim that test answers '
              'were never inspected in this session, even though test.jsonl files were only hashed. '
              'The report intentionally does not reproduce that material. No artifact generated from it is released.\n\n'
              '## Integrity and limitations\n\n'
              'See checkpoint_verification.json for every check and exact prior-checkpoint drift. '
              'AUTONOMOUS_RULES.md may differ because of the new owner directive; artifact drift is checked separately. '
              'All writes are inside DXA-FT; original DANA files are only hashed/read. Source-file inventory is not '
              'a knowledge-case or concept inventory. No semantic coverage percentage, new QA quality, duplicate '
              'clearance or unsupported-claim clearance is inferred from metadata. AI review is not expert approval. '
              'No paid API, model loading, RAG, dataset release, fine-tuning, evaluation or Stage 8 was executed.\n\n'
              '## Recovery handoff\n\n' + next_action + '\n\n'
              'Use narrow structured readers with explicit metadata allowlists; never print mixed-split exports. '
              'No new owner approval is required merely to resume the already authorized coverage/expansion plan '
              'in a fresh context. Training still needs approval after candidate QA.\n')
    (out / 'stage_execution_report.md').write_text(detail, encoding='utf-8')
    state_path = ROOT / 'agent/PROJECT_STATE.md'
    previous = state_path.read_text(encoding='utf-8-sig')
    previous = previous.replace('## CURRENT VERIFIED CHECKPOINT - OWNER-APPROVED CONTINUATION',
                                '## Historical V5 checkpoint - superseded next-action directive', 1)
    previous = previous.replace('This section is authoritative; older checkpoints below are historical.',
                                'Historical V5 results remain valid; current authorization and next action are above.', 1)
    current = ('# DXA-FT PROJECT STATE\n\n## CURRENT VERIFIED CHECKPOINT - COVERAGE PREFLIGHT AND CONTEXT ISOLATION\n\n'
               'This section is authoritative. Latest owner rules authorize coverage audit and expansion only; '
               'V6 training requires approval. Stage 8 remains blocked.\n\n' + report + '\n\n'
               'The saved split metadata contains only case_id, video_id, primary_category and split. '
               'Continue in a fresh context with these files; the original split manifest contains test answers.\n\n')
    state_path.write_text(current + previous.removeprefix('# DXA-FT PROJECT STATE').lstrip(), encoding='utf-8')
    # Verify all deliverables before reporting successful packaging.
    assert all(read(out / name) is not None for name in [
        'checkpoint_verification.json', 'split_metadata_ONLY.json', 'excluded_source_groups.json',
        'source_file_inventory.json', 'preservation_before.json', 'preservation_after.json'])
    assert report in state_path.read_text(encoding='utf-8')
    assert (out / 'stage_execution_report.md').stat().st_size > 0
    print(report)


if __name__ == '__main__':
    main()
