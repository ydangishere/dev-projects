"""Versioned, source-separated continuation. No held-out answer training input."""
import argparse
import copy
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from semantic_context_qa import ROOT, SOURCE, read, save, sha
from build_dataset_v3 import normalized

RUN = ROOT / 'data/audit/resume_checkpoint/20261208T021612Z'
PRIOR = ROOT / 'data/audit/semantic_context_qa/20261208T000357Z'


def report(name, stage, quality, processed, completed, unresolved, next_action, details, execution='PASS'):
    now = datetime.now(timezone.utc)
    elapsed = (now - datetime.fromisoformat(read(RUN / 'checkpoint_verification.json')['started_at_utc'])).total_seconds()
    text = '\n'.join([
        '========== FINAL EXECUTION REPORT ==========', 'Project: DXA-FT', 'Agent: Codex',
        'Stage: ' + stage, 'Task: ' + name, 'Execution status: ' + execution,
        'Quality status: ' + quality, 'Agent status: CONTINUING; STAGE 8 BLOCKED',
        'Processed: ' + processed, 'Completed: ' + completed, 'Unresolved: ' + unresolved,
        'Errors: 0 task execution errors; earlier discovery of configs/train_v3.json failed and was corrected to configs/qlora_v3.json',
        'Failure reason: No task failure; downstream model quality is not established',
        f'Duration: {elapsed:.2f} seconds cumulative since resume verification; initial inspection excluded',
        'Output: ' + RUN.relative_to(ROOT).as_posix(), 'Next action: ' + next_action,
        '============================================', ''])
    (RUN / (name + '_execution_report.txt')).write_text(text, encoding='utf-8')
    (RUN / (name + '_stage_report.md')).write_text(text + '\n' + details, encoding='utf-8')
    with (ROOT / 'agent/PROJECT_STATE.md').open('a', encoding='utf-8') as f:
        f.write('\n\n## Verified continuation - ' + name + '\n\n' + text)
    print(text)


def owner():
    records = {}
    for cid in ['C59', 'C77']:
        files = sorted((ROOT / 'data/audit/owner_decisions').glob(cid + '-*.txt'))
        assert files
        path = files[-1]
        text = path.read_text(encoding='utf-8-sig')
        assert 'Reviewer: Project Owner' in text and 'Decision: OWNER_APPROVED' in text
        q = text.split('Approved Question:', 1)[1].split('Approved Answer:', 1)[0].strip()
        a = text.split('Approved Answer:', 1)[1].split('Evidence:', 1)[0].strip()
        assert q and a and 'Limitations:' in text
        if cid == 'C59':
            assert 'OWNER_APPROVED_UPDATED' in text and 'Supersedes: All previous C59 owner decisions.' in text
            assert 'Measurement unit remains unverified.' in text
        records[cid] = {'case_id': cid, 'owner_file': path.relative_to(ROOT).as_posix(),
                        'sha256': sha(path), 'approved_question': q, 'approved_answer': a,
                        'verbatim_decision': text, 'training_use_allowed': False,
                        'independent_expert_verification': False}
    rubric = read(PRIOR / 'validation_rubric.json')
    rubric['owner_decisions'] = records
    rubric['purpose'] = 'Evaluation only; original six prompts and separately clarified C59/C77 prompts. Never training input.'
    rubric['records']['C59']['expected_content'] = records['C59']['approved_answer']
    rubric['records']['C59']['reference_limitation'] = '125cc is owner-provided context. 9.5-10.5 retained without unit; no invented/conversion unit or universal 125cc specification. Owner approval is not expert verification.'
    rubric['records']['C77']['expected_content'] = records['C77']['approved_answer']
    rubric['records']['C77']['reference_limitation'] = 'Exact component and lubrication point unverified. No invented lubricant application or replacement. Owner approval is not expert verification.'
    save(RUN / 'evaluation_clarifications_v1.json', rubric)
    save(RUN / 'owner_decision_verification.json', {'execution_status': 'PASS', 'records': records,
          'original_scores_preserved_sha256': sha(ROOT / 'data/evaluation/validation_v3/semantic_scores.json'),
          'remaining_model_quality': 'V3 0/6; 4 serious hallucinations; 1 broken',
          'cycle_ledger': {'used_before_session': 1, 'maximum': 3}})
    report('owner_verification', 'Stage 7 / evaluation clarification', 'PASS - OWNER APPROVED LIMITED SCOPE; MODEL QUALITY STILL FAIL',
           '2 owner decisions; 9 checkpoint checks', '2 latest decisions verified; versioned evaluation rubric recorded',
           'C59 unit, C77 precise component/lubrication remain outside approved scope',
           'Source-separated training remediation and Final Dataset QA; no training on C59/C77.',
           'Original decisions retained verbatim with hashes. Latest C59 supersedes all earlier interpretations. Existing scores unchanged. The resume verifier missed .txt decisions in its recent-file discovery; explicit filename inventory found and verified both. This discovery limitation is not evidence that decisions were absent.')


def qa():
    assert read(ROOT / 'data/evaluation/validation_v4/dual_semantic_scores.json')['quality_status'] == 'FAIL'
    changes = read(RUN / 'training_remediation_v5.json')
    train = {r['case_id']: r for r in map(json.loads, (ROOT / 'data/splits/dataset_v4/train.jsonl').read_text(encoding='utf-8-sig').splitlines())}
    metadata = list(csv.DictReader((ROOT / 'data/splits/stage_6_3/split_manifest.csv').open(encoding='utf-8-sig', newline='')))
    held_ids = {r['case_id'] for r in metadata if r['split'] != 'train'}
    held_sources = {r['video_id'] for r in metadata if r['split'] != 'train'}
    candidates = read(PRIOR / 'reviewed_candidates.json')['records']
    assert len(candidates) == 40
    reviews = []
    for row in candidates:
        cid = row['case_id']
        assert train[cid]['question'] == row['revised_question'] and train[cid]['answer'] == row['revised_answer']
        if cid in ['T01', 'T02']:
            reviews.append({'case_id': cid, 'status': 'OWNER_CONFIRMED_PRESERVED'})
            continue
        source = SOURCE / 'clean' / (row['video_id'] + '.txt')
        text = source.read_text(encoding='utf-8-sig')
        assert sha(source) == read(RUN / 'preservation_before.json')['source'][source.relative_to(SOURCE).as_posix()]
        quotes = [q for g in row['qa_evidence'] for q in g['exact_source_quotes']]
        assert quotes and all(q in text for q in quotes), cid
        reviews.append({'case_id': cid, 'status': 'PRIOR_SEMANTIC_REVIEW_CARRIED_FORWARD',
                        'source_sha256': sha(source), 'citation_integrity': True,
                        'semantic_review': str(PRIOR.relative_to(ROOT) / 'qa_results.json')})
    newreviews = []
    for cid, d in changes.items():
        assert cid in train and cid not in held_ids and train[cid]['video_id'] not in held_sources
        assert cid not in ['T01', 'T02'] and d['semantic_quality_pass'] is True
        path = SOURCE / 'clean' / (train[cid]['video_id'] + '.txt')
        text = path.read_text(encoding='utf-8-sig')
        quotes = [l for l in text.splitlines() if any(l.startswith(f'[{t}] ') for t in d['timestamps'])]
        assert len(quotes) == len(d['timestamps'])
        newreviews.append({'case_id': cid, **d, 'source_path': str(path), 'source_sha256': sha(path),
                           'exact_quotes': quotes, 'before_question': train[cid]['question'],
                           'before_answer': train[cid]['answer'], 'held_out_source_excluded': True})
    assert len(newreviews) == 6
    save(RUN / 'final_dataset_qa_v5.json', {'quality_status': 'PASS - SOURCE-TEXT AI QA',
         'dataset_build_authorized': True, 'training_authorized': False,
         'original_40_records': reviews, 'new_semantic_reviews': newreviews,
         'unresolved_in_rewritten_scope': [], 'independent_expert_verification': False,
         'note': '38 prior technical judgments reused with actual quote/hash revalidation; not inferred from evidence IDs. Six new judgments supplied by explicit AI source review. Other V3 records unchanged; no claim of independent expert review of all 100.'})
    report('final_qa_v5', 'Stage 7 / Final Dataset QA', 'PASS - SOURCE-TEXT AI QA',
           '40 prior candidates revalidated; 6 additional training-source records reviewed',
           '40 decisions preserved; 6 scoped corrections supported by complete original transcripts',
           'No ambiguity within rewritten questions; excluded visual details and calibration certification remain unverified',
           'Build Dataset V5 and run all integrity/source-separation/512-token gates before training.',
           'New corrections remove false causal framing and unsupported generality. Each source belongs to the training split. Original full transcripts were read; exact passages and source hashes are recorded. C59/C77 decisions were not copied into training.')


def build():
    assert read(ROOT / 'data/evaluation/validation_v4/dual_semantic_scores.json')['quality_status'] == 'FAIL'
    assert read(RUN / 'final_dataset_qa_v5.json')['dataset_build_authorized']
    started = datetime.now(timezone.utc)
    source = ROOT / 'data/splits/dataset_v4'
    rows = [json.loads(l) for l in (source / 'train.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    old = copy.deepcopy(rows)
    changes = read(RUN / 'training_remediation_v5.json')
    metadata = list(csv.DictReader((ROOT / 'data/splits/stage_6_3/split_manifest.csv').open(encoding='utf-8-sig', newline='')))
    held = [r for r in metadata if r['split'] != 'train']
    assert len(rows) == len({r['case_id'] for r in rows}) == 100
    assert {r['case_id'] for r in rows} == {r['case_id'] for r in metadata if r['split'] == 'train'}
    assert not {r['case_id'] for r in rows} & {r['case_id'] for r in held}
    assert not {r['video_id'] for r in rows if r['video_id']} & {r['video_id'] for r in held}
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(ROOT / 'models/Qwen2.5-3B-Instruct', local_files_only=True, trust_remote_code=False)
    lengths = []
    for row in rows:
        if row['case_id'] in changes:
            d = changes[row['case_id']]
            row['question'], row['answer'] = d['question'], d['answer']
            row['messages'] = [row['messages'][0], {'role': 'user', 'content': row['question']}, {'role': 'assistant', 'content': row['answer']}]
            row['text'] = tok.apply_chat_template(row['messages'], tokenize=False, add_generation_prompt=False)
            row['token_count'] = len(tok(row['text'], add_special_tokens=False)['input_ids'])
        assert [m['role'] for m in row['messages']] == ['system','user','assistant']
        assert all(m['content'].strip() for m in row['messages'])
        assert row['messages'][1]['content'] == row['question'] and row['messages'][2]['content'] == row['answer']
        assert not any(x in row['question'] + row['answer'] for x in ['<|im_start|>','<|im_end|>'])
        full = tok.apply_chat_template(row['messages'], tokenize=False, add_generation_prompt=False)
        assert full == row['text']
        ids = tok(full, add_special_tokens=False)['input_ids']
        prefix = tok(tok.apply_chat_template(row['messages'][:-1], tokenize=False, add_generation_prompt=True), add_special_tokens=False)['input_ids']
        assert ids[:len(prefix)] == prefix and len(prefix) < len(ids) <= 512
        assert row['token_count'] == len(ids)
        lengths.append(len(ids))
        if row['case_id'] not in changes:
            assert row == next(r for r in old if r['case_id'] == row['case_id'])
    assert max(Counter(normalized(r['question']) for r in rows).values()) == 1
    assert max(Counter(normalized(r['question']+' '+r['answer']) for r in rows).values()) == 1
    assert not {normalized(r['question']) for r in rows} & {normalized(r['question']) for r in held}
    hashes = {s: sha(source / (s+'.jsonl')) for s in ['validation','test']}
    for s,h in hashes.items():
        assert h == read(source / 'build_manifest.json')['held_out_hashes'][s]
        assert h == sha(ROOT / 'data/splits/stage_7_4_2' / (s+'.jsonl'))
    target = ROOT / 'data/splits/dataset_v5'
    target.mkdir(exist_ok=False)
    with (target / 'train.jsonl').open('x', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    for s in hashes:
        with (target / (s+'.jsonl')).open('xb') as f: f.write((source / (s+'.jsonl')).read_bytes())
        assert sha(target / (s+'.jsonl')) == hashes[s]
    result = {'execution_status':'PASS', 'quality_status':'PASS', 'training_authorized':True,
              'records':100, 'changed_records':sum(a!=b for a,b in zip(old,rows)), 'max_tokens':max(lengths),
              'train_sha256':sha(target / 'train.jsonl'), 'held_out_hashes':hashes,
              'duplicates':[], 'source_group_leakage':[], 'test_decoded':False,
              'qa_report':str((RUN / 'final_dataset_qa_v5.json').relative_to(ROOT)),
              'cycle':3, 'maximum_cycles':3, 'stage_8_started':False,
              'duration_seconds':(datetime.now(timezone.utc)-started).total_seconds()}
    save(target / 'build_manifest.json', result)
    save(RUN / 'build_v5_results.json', result)
    report('build_v5', 'Stage 7 / Dataset V5 build', 'PASS', '100 records; all required build gates',
           f"6 changed; 94 unchanged; maximum {max(lengths)} tokens; validation/test byte-identical", 'None in build gates',
           'Fresh-base local QLoRA V5, cycle 3 of maximum 3; validation early stopping.',
           json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('task', choices=['owner','qa','build'])
    args=parser.parse_args()
    {'owner':owner,'qa':qa,'build':build}[args.task]()
