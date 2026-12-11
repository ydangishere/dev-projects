"""Build V3 only after explicit semantic QA; never train or decode held-out test.

Archived split metadata supplies source IDs and question fingerprints for leakage
checks. Test is copied and hashed as opaque bytes; answers are never training input.
Failed candidates stay in the audit directory and are not released.
"""
import argparse
import copy
import csv
import json
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from semantic_context_qa import ROOT, read, save, sha


def normalized(s):
    return ' '.join(unicodedata.normalize('NFC', s).casefold().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--qa', required=True)
    parser.add_argument('--attempt', type=int, default=1, choices=[1, 2, 3])
    args = parser.parse_args()
    started = datetime.now(timezone.utc)
    qa = (ROOT / args.qa).resolve()
    assert qa.is_relative_to(ROOT / 'data/audit/semantic_context_qa')
    out = qa / f'build_attempt_{args.attempt}'
    out.mkdir(exist_ok=False)
    summary = read(qa / 'qa_results.json')['summary']
    assert summary['quality_status'] == 'PASS - SOURCE-TEXT AI QA'
    assert summary['dataset_build_authorized'] is True
    source = ROOT / 'data/splits/stage_7_4_2'
    old = [json.loads(l) for l in (source / 'train.jsonl').read_text(encoding='utf-8-sig').splitlines() if l.strip()]
    candidates = {r['case_id']: r for r in read(qa / 'reviewed_candidates.json')['records']}
    assert len(candidates) == 40
    assert len(old) == len({r['case_id'] for r in old}) == 100
    rows = copy.deepcopy(old)
    holdout_hashes = {s: sha(source / f'{s}.jsonl') for s in ['validation', 'test']}
    # Only selected metadata/fingerprints are retained from the archived manifest.
    metadata = []
    with (ROOT / 'data/splits/stage_6_3/split_manifest.csv').open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            metadata.append({k: r[k] for k in ['case_id', 'video_id', 'split']} |
                            {'question_normalized': normalized(r['question'])})
    assert len(metadata) == 112
    by_split = {s: [r for r in metadata if r['split'] == s] for s in ['train', 'validation', 'test']}
    assert [len(by_split[s]) for s in by_split] == [100, 6, 6]
    assert {r['case_id'] for r in old} == {r['case_id'] for r in by_split['train']}
    # Before any tokenization, verify unchanged held-out bytes against the original QA checkpoint.
    checkpoint = read(qa / 'preservation_before.json')['local']
    for s, h in holdout_hashes.items():
        assert h == checkpoint[(source / f'{s}.jsonl').relative_to(ROOT).as_posix()]
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(ROOT / 'models/Qwen2.5-3B-Instruct',
                                              local_files_only=True, trust_remote_code=False)
    lengths, errors = [], []
    for row in rows:
        cid = row['case_id']
        if cid in candidates:
            row['question'] = candidates[cid]['revised_question']
            row['answer'] = candidates[cid]['revised_answer']
        assert row['video_id'] == next(r['video_id'] for r in by_split['train'] if r['case_id'] == cid)
        row['messages'] = [row['messages'][0], {'role': 'user', 'content': row['question']},
                           {'role': 'assistant', 'content': row['answer']}]
        assert [m['role'] for m in row['messages']] == ['system', 'user', 'assistant']
        assert all(m['content'].strip() for m in row['messages'])
        assert not any(t in row['question'] + row['answer'] for t in ['<|im_start|>', '<|im_end|>'])
        full = tokenizer.apply_chat_template(row['messages'], tokenize=False, add_generation_prompt=False)
        ids = tokenizer(full, add_special_tokens=False)['input_ids']
        prompt = tokenizer.apply_chat_template(row['messages'][:-1], tokenize=False, add_generation_prompt=True)
        prefix = tokenizer(prompt, add_special_tokens=False)['input_ids']
        assert ids[:len(prefix)] == prefix and len(ids) > len(prefix)
        row['text'], row['token_count'] = full, len(ids)
        lengths.append({'case_id': cid, 'tokens': len(ids), 'assistant_tokens': len(ids) - len(prefix)})
        if len(ids) > 512:
            errors.append(f'{cid}: {len(ids)} tokens exceeds 512; no truncation applied')
        if cid in {'T01', 'T02'}:
            assert row == next(r for r in old if r['case_id'] == cid)
    duplicates = [q for q, n in Counter(normalized(r['question']) for r in rows).items() if n > 1]
    if duplicates:
        errors.append(f'{len(duplicates)} duplicate training questions')
    leakage = []
    train_sources = {r['video_id'] for r in rows if r['video_id']}
    train_questions = {normalized(r['question']) for r in rows}
    for s in ['validation', 'test']:
        sources = {r['video_id'] for r in by_split[s] if r['video_id']}
        questions = {r['question_normalized'] for r in by_split[s]}
        if train_sources & sources:
            leakage.append({'split': s, 'overlap_sources': sorted(train_sources & sources)})
        if train_questions & questions:
            leakage.append({'split': s, 'overlap_questions': len(train_questions & questions)})
    if leakage:
        errors.append('Cross-split source/question leakage')
    target = ROOT / 'data/splits/dataset_v3'
    candidate_file = out / 'train_candidate_NOT_RELEASED.jsonl'
    with candidate_file.open('x', encoding='utf-8', newline='\n') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    passed = not errors
    if passed:
        target.mkdir(exist_ok=False)
        with (target / 'train.jsonl').open('xb') as f:
            f.write(candidate_file.read_bytes())
        for s in ['validation', 'test']:
            with (target / f'{s}.jsonl').open('xb') as f:
                f.write((source / f'{s}.jsonl').read_bytes())
            assert sha(target / f'{s}.jsonl') == holdout_hashes[s]
    result = {'execution_status': 'PASS', 'quality_status': 'PASS' if passed else 'FAIL',
              'stage': 'Dataset V3 build', 'records': 100, 'reviewed_candidate_records_applied': 40,
              'actual_changed_training_records': sum(a != b for a, b in zip(old, rows)),
              'max_tokens': max(r['tokens'] for r in lengths), 'token_lengths': lengths,
              'errors': errors, 'duplicates': duplicates, 'leakage': leakage,
              'held_out_hashes': holdout_hashes, 'held_out_test_content_decoded': False,
              'held_out_answers_used_for_training': False, 'manifest_metadata_only': True,
              'semantic_leakage_fully_verified': False,
              'dataset_released': passed, 'training_authorized': passed,
              'output_dataset': target.relative_to(ROOT).as_posix() if passed else None,
              'stage_8_started': False, 'attempt': args.attempt,
              'duration_seconds': round((datetime.now(timezone.utc) - started).total_seconds(), 2)}
    save(out / 'build_results.json', result)
    if passed:
        save(target / 'build_manifest.json', {**result, 'qa_report': args.qa + '/qa_results.json',
                                             'train_sha256': sha(target / 'train.jsonl')})
    next_action = 'Run fresh-base local QLoRA V3 with validation early stopping.' if passed else 'Resolve build errors without lowering gates; do not train.'
    report = '\n'.join(['========== FINAL EXECUTION REPORT ==========', 'Project: DXA-FT; Agent: Codex',
        'Stage: Dataset V3 build', f'Task: Build attempt {args.attempt}',
        'Execution status: PASS', 'Quality status: ' + result['quality_status'],
        'Processed: 100 training records; validation/test copied as opaque bytes only on PASS',
        f"Completed: 100 format/token checks; max tokens={result['max_tokens']}",
        f'Errors: {len(errors)} quality blockers; 0 execution errors',
        'Failure reason: ' + ('; '.join(errors) if errors else 'None'),
        f"Duration: {result['duration_seconds']} seconds", f'Output: {out.relative_to(ROOT).as_posix()}',
        'Next action: ' + next_action, '============================================', ''])
    (out / 'final_execution_report.txt').write_text(report, encoding='utf-8')
    with (ROOT / 'agent/PROJECT_STATE.md').open('a', encoding='utf-8') as f:
        f.write('\n\n## Latest verified execution - Dataset V3 build, 2026-12-08\n\n' + report)
    print(report)


if __name__ == '__main__':
    main()
