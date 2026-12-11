"""Package explicit semantic judgments; quote checks are integrity, not truth tests.

Only the nine pending records may change. The 31 completed decisions are reused.
No model, held-out content, external writes or dataset release in this script.
"""
import argparse
import copy
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data')
PRIOR = ROOT / 'data/audit/original_source_qa/20261207_source_followup'
FIRST = ROOT / 'data/audit/final_dataset_qa/20261207T144116Z'
EXPECTED = {'C73', 'C41', 'C47', 'C48', 'C49', 'C101', 'C102', 'C108', 'C115'}


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()


def save(p, obj):
    with p.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    out = (ROOT / args.output).resolve()
    assert out.is_relative_to(ROOT / 'data/audit/semantic_context_qa')
    start = read(out / 'preservation_before.json')
    decisions = read(out / 'semantic_decisions.json')
    assert set(decisions) == EXPECTED
    old = read(PRIOR / 'reviewed_candidates_NOT_RELEASED.json')['records']
    records = copy.deepcopy(old)
    prior_results = {r['case_id']: r for r in read(FIRST / 'qa_results.json')['records']}
    train = {r['case_id']: r for r in map(json.loads, (ROOT / 'data/splits/stage_7_4_2/train.jsonl').read_text(encoding='utf-8-sig').splitlines())}
    assert len(train) == 100 and len(records) == 40
    assert len({r['case_id'] for r in records}) == 40
    errors, reviews, edits = [], [], []
    for row in records:
        cid = row['case_id']
        assert cid in train
        assert row['question'] == train[cid]['question']
        assert row['original_answer'] == train[cid]['answer']
        if cid in decisions:
            d = decisions[cid]
            assert d['status'] == 'CORRECTED_SOURCE_SUPPORTED_AI_REVIEW'
            assert d['semantic_quality_pass'] is True
            assert all(d.get(k) for k in ['finding', 'removed_claims', 'remaining_out_of_scope', 'cross_reference_assessment'])
            source = SOURCE / 'clean' / (row['video_id'] + '.txt')
            content = source.read_text(encoding='utf-8-sig')
            assert sha(source) == start['source'][source.relative_to(SOURCE).as_posix()]
            groups = []
            for g in d['evidence_groups']:
                quotes = []
                for stamp in g['timestamps']:
                    hits = [line for line in content.splitlines() if line.startswith(f'[{stamp}] ')]
                    assert len(hits) == 1, (cid, stamp)
                    quotes.extend(hits)
                groups.append({**g, 'exact_source_quotes': quotes})
            changes = {}
            for field in ['revised_question', 'revised_answer']:
                assert d[field].strip()
                changes[field] = {'before': row[field], 'after': d[field]}
                row[field] = d[field]
            row['review_status'] = d['status']
            row['qa_evidence'] = groups
            edits.append({'case_id': cid, 'changes': changes})
            reviews.append({'case_id': cid, **d, 'evidence_groups': groups,
                            'source_sha256': sha(source), 'independent_expert_verification': False})
        else:
            assert row == next(r for r in old if r['case_id'] == cid)
            reviews.append({'case_id': cid, 'status': prior_results[cid]['status'],
                            'carried_forward_from': str(FIRST.relative_to(ROOT) / 'qa_results.json'),
                            'finding': prior_results[cid]['finding']})
        if cid in {'T01', 'T02'}:
            assert row['revised_question'] == train[cid]['question']
            assert row['revised_answer'] == train[cid]['answer']
        else:
            # Revalidate existing exact citations, without repeating completed semantic review.
            source = '\n'.join(row['source_evidence'])
            assert row['qa_evidence']
            for group in row['qa_evidence']:
                assert group['exact_source_quotes']
                assert all(q in source for q in group['exact_source_quotes']), cid
    assert {e['case_id'] for e in edits} == EXPECTED
    local_after = {name: sha(ROOT / name) for name in start['local']}
    source_after = {p.relative_to(SOURCE).as_posix(): sha(p) for p in SOURCE.rglob('*') if p.is_file()}
    for label, before, after in [('local', start['local'], local_after), ('source', start['source'], source_after)]:
        errors.extend(f'{label}: {n}' for n in before.keys() | after.keys() if before.get(n) != after.get(n))
    assert not errors, errors
    assert set(start['prior_checkpoint_drift']) <= {'agent/AUTONOMOUS_RULES.md'}
    counts = dict(Counter(r['status'] for r in reviews))
    summary = {
        'project': 'DXA-FT', 'stage': '7.9.4.2 / Final Dataset QA',
        'execution_status': 'PASS', 'quality_status': 'PASS - SOURCE-TEXT AI QA',
        'processed_records': 40, 'new_semantic_reviews': 9, 'carried_forward_records': 31,
        'counts': counts, 'unresolved_in_rewritten_scope': [],
        'original_full_procedures_verified': False,
        'independent_expert_verification': False,
        'authorization': 'AUTONOMOUS_RULES.md owner directive explicitly permits narrowing questions and answers to supported specificity.',
        'baseline_note': 'AUTONOMOUS_RULES.md changed before session to add semantic-context directive; all other prior protected hashes match.',
        'protected_local_files': len(local_after), 'protected_source_files': len(source_after),
        'execution_errors': errors, 'remediation_cycles': 1, 'execution_retries': 0,
        'dataset_build_authorized': True, 'training_authorized': False,
        'stage_8_started': False, 'held_out_answers_used_for_training': False,
        'source_scope': 'Complete original clean transcripts for seven target videos; related source transcripts and 125-case knowledge catalog. Raw media not reviewed. Related non-training cases excluded as QA input.',
        'started_at_utc': start['started_at_utc'], 'ended_at_utc': datetime.now(timezone.utc).isoformat(),
        'next_action': 'Run new versioned Dataset V3 build and its integrity/leakage/chat/512-token gates before any training.'
    }
    save(out / 'qa_results.json', {'summary': summary, 'records': reviews, 'content_edits': edits})
    save(out / 'reviewed_candidates.json', {'dataset_build_authorized': True, 'training_authorized': False, 'records': records})
    save(out / 'preservation_after_qa.json', {'local': local_after, 'source': source_after, 'errors': errors})
    detail = ['# Semantic context remediation', '',
              'Quality PASS applies only to the narrowed questions below. It is source-text AI review, not expert certification.',
              'Prior 31 records and both owner confirmations are unchanged. No dataset/model released by this task.', '']
    for r in reviews:
        if r['case_id'] not in decisions:
            continue
        detail += [f"## {r['case_id']}", '', r['revised_question'], '', r['revised_answer'], '',
                   r['finding'], '', 'Cross-reference: ' + r['cross_reference_assessment'], '',
                   'Still unverified outside rewritten scope: ' + r['remaining_out_of_scope'], '']
        for g in r['evidence_groups']:
            detail += ['> ' + q for q in g['exact_source_quotes']]
        detail += ['']
    (out / 'semantic_review_report.md').write_text('\n'.join(detail), encoding='utf-8')
    duration = (datetime.now(timezone.utc) - datetime.fromisoformat(start['started_at_utc'])).total_seconds()
    report = '\n'.join(['========== FINAL EXECUTION REPORT ==========', 'Project: DXA-FT; Agent: Codex',
        'Stage: 7.9.4.2 / Final Dataset QA', 'Task: Semantic context remediation and all-40 integrity QA',
        'Execution status: PASS', 'Quality status: PASS - SOURCE-TEXT AI QA (not independent expert verification)',
        'Agent status: CONTINUING TO DATASET V3 BUILD GATES',
        'Processed: 40 candidates; 9 new semantic reviews; 31 prior decisions preserved',
        'Completed: 9 rewritten-scope resolutions; 2 owner-confirmed records exact',
        'Unresolved: 0 within rewritten questions; original full procedures/specifications remain unverified',
        'Errors: 0 execution/integrity errors in QA packaging',
        'Failure reason: None for this task; no training approval until build gates pass',
        f'Duration: {duration:.2f} seconds from preservation snapshot; initial discovery excluded',
        f'Output: {out.relative_to(ROOT).as_posix()}', 'Next action: ' + summary['next_action'],
        '============================================', ''])
    (out / 'qa_execution_report.txt').write_text(report, encoding='utf-8')
    with (ROOT / 'agent/PROJECT_STATE.md').open('a', encoding='utf-8') as f:
        f.write('\n\n## Latest verified execution - semantic context QA, 2026-12-08\n\n' + report +
                '\nThis entry supersedes the earlier NEXT ACTION for the nine original questions. '
                'The new owner directive permits explicit scope narrowing; detailed decisions and '
                'remaining excluded specifications are saved in semantic_review_report.md. '
                'Build gates have not yet run; V3 training and Stage 8 remain blocked.\n')
    print(report)


if __name__ == '__main__':
    main()
