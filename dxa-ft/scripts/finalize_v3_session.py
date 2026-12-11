"""Finalize the verified V3 session; no training or evaluation is performed here."""
import json
from datetime import datetime, timezone
from pathlib import Path
from semantic_context_qa import ROOT, SOURCE, read, save, sha

OUT = ROOT / 'data/audit/semantic_context_qa/20261208T000357Z'
EV = ROOT / 'data/evaluation/validation_v3'
before = read(OUT / 'preservation_before.json')
scores = read(EV / 'semantic_scores.json')
training = read(ROOT / 'outputs/dxa-ft-v3/training_summary.json')
inference = read(EV / 'inference_summary.json')
build = read(OUT / 'build_attempt_1/build_results.json')
change_counts = read(OUT / 'build_attempt_1/change_count_verification.json')
qa = read(OUT / 'qa_results.json')['summary']

local = {n: sha(ROOT / n) for n in before['local']}
source = {p.relative_to(SOURCE).as_posix(): sha(p) for p in SOURCE.rglob('*') if p.is_file()}
errors = []
for label, old, new in [('local', before['local'], local), ('source', before['source'], source)]:
    errors.extend(f'{label}: {n}' for n in old.keys() | new.keys() if old.get(n) != new.get(n))
manifest = read(ROOT / 'data/splits/dataset_v3/build_manifest.json')
assert sha(ROOT / 'data/splits/dataset_v3/train.jsonl') == manifest['train_sha256']
for split in ['validation', 'test']:
    assert sha(ROOT / f'data/splits/dataset_v3/{split}.jsonl') == manifest['held_out_hashes'][split]
    assert sha(ROOT / f'data/splits/stage_7_4_2/{split}.jsonl') == manifest['held_out_hashes'][split]
assert training['execution_status'] == 'PASS'
assert scores['correct'] == 0 and scores['total'] == 6
assert len(read(EV / 'validation_results.json')) == 6
old = read(ROOT / 'data/audit/original_source_qa/20261207_source_followup/reviewed_candidates_NOT_RELEASED.json')['records']
new = read(OUT / 'reviewed_candidates.json')['records']
pending = set(read(OUT / 'semantic_decisions.json'))
assert all(a == b for a, b in zip(old, new) if a['case_id'] not in pending)
assert not errors, errors
save(OUT / 'preservation_after.json', {'local': local, 'source': source, 'errors': errors,
                                      'v3_heldout_byte_preservation': True, 'frozen_v3_training_hash_unchanged': True})

ended = datetime.now(timezone.utc)
duration = round((ended - datetime.fromisoformat(before['started_at_utc'])).total_seconds(), 2)
stop = ('V3 validation failed (0/6 accepted, four serious hallucination records, one broken generation). '
        'Return-to-remediation assessment found unresolved technical evidence in C59 measurement quantity/unit '
        'and C77 brake/lever identification. QUALITY_GATE.md requires owner review for ambiguous evidence; '
        'automatic correction would require guessing or contaminating training with validation material. '
        'Stage 8 remains blocked. No repeated unchanged training was run.')
summary = {
    'project': 'DXA-FT', 'agent': 'Codex', 'stage': 'V3 validation / return-to-remediation assessment',
    'execution_status': 'PASS', 'quality_status': 'FAIL - OWNER REVIEW REQUIRED',
    'agent_status': 'STOPPED AT QUALITY GATE BEFORE STAGE 8',
    'new_semantic_reviews': 9, 'carried_forward_reviews': 31, 'final_qa_records': 40,
    'dataset_records': 100, 'actual_changed_training_records': change_counts['actual_changed_training_records'],
    'validation_completed': 6, 'validation_correct': 0, 'unresolved_validation_records': 6,
    'serious_hallucination_records': 4, 'broken_or_off_topic_records': 1,
    'training_epochs': training['epochs_completed'], 'optimizer_steps': training['optimizer_steps'],
    'best_epoch': training['best_epoch'], 'best_validation_loss': training['best_validation_loss'],
    'training_duration_seconds': training['elapsed_seconds'],
    'training_peak_allocated_vram_gib': training['peak_allocated_vram_gib'],
    'inference_average_latency_seconds': inference['average_latency_seconds'],
    'execution_errors_remaining': [], 'preservation_errors': errors,
    'protected_local_files': len(local), 'protected_source_files': len(source),
    'session_duration_seconds': duration, 'duration_scope': 'Preservation snapshot through final packaging; initial discovery excluded',
    'started_at_utc': before['started_at_utc'], 'ended_at_utc': ended.isoformat(),
    'semantic_remediation_cycles': 1, 'v3_training_cycles': 1, 'maximum_remediation_cycles': 3,
    'paid_api_used': False, 'rag_introduced': False, 'held_out_test_evaluated': False,
    'stage_8_started': False, 'stop_reason': stop, 'next_action': scores['next_action'],
    'limitations': ['AI source review is not independent expert verification.',
                   'The nine original broad procedures remain unverified outside the rewritten question scope.',
                   'The full original-source catalog includes sources of held-out cases; test files were not decoded or evaluated, and no held-out answers were training input.',
                   'Six validation examples cannot establish production readiness.'],
    'discovery_recoveries': ['Wrong guessed config filename corrected to existing qlora_v2.json before training.',
                            'Default PowerShell display encoding and truncated source output corrected by explicit UTF-8 bounded rereads.'],
    'metadata_correction': 'Build candidate_edits=40 meant candidate slots applied; actual changed training rows=38. Supplemental change_count_verification.json records this without altering released dataset bytes.'
}
save(OUT / 'session_summary.json', summary)
report = '\n'.join([
    '========== FINAL EXECUTION REPORT ==========',
    'Project: DXA-FT', 'Agent: Codex', 'Stage: V3 validation / return-to-remediation assessment',
    'Task: Resume nine semantic QA blockers, build/train V3, evaluate all six validation cases',
    'Execution status: PASS', 'Quality status: FAIL - OWNER REVIEW REQUIRED',
    'Agent status: STOPPED AT QUALITY GATE BEFORE STAGE 8',
    'Processed: 9 new semantic reviews; 40 final QA records; 100 training records; 6 validation answers',
    'Completed: Nine rewritten-scope resolutions; prior 31 retained; Dataset V3 built; 4 training epochs/100 steps; 6/6 scored',
    'Unresolved: 6 validation failures; 0/6 accepted correct; 4 serious hallucination cases; 1 broken generation',
    'Errors: 0 remaining execution/integrity errors. Validation errors are quality failures, not execution errors.',
    'Blockers: C59 measurement terminology/unit; C77 component/location; unsupported model repairs and repetition',
    'Stop reason: ' + stop,
    f'Duration: {duration:.2f} seconds from snapshot; training {training["elapsed_seconds"]:.2f} seconds; generation 72.31 seconds',
    f'Best checkpoint: epoch {training["best_epoch"]}; validation loss {training["best_validation_loss"]:.6f}; early stopping after epoch 4',
    f'Preservation: {len(local)} protected local files and {len(source)} original-source files unchanged; V3 validation/test byte-identical',
    'Output: data/audit/semantic_context_qa/20261208T000357Z/; data/splits/dataset_v3/; outputs/dxa-ft-v3/; data/evaluation/validation_v3/',
    'Next action: ' + scores['next_action'],
    'Limits: No expert certification, held-out test evaluation, paid API, RAG or Stage 8. One remediation/training cycle; mandatory ambiguity stop before further retries.',
    '============================================', ''
])
with (OUT / 'final_execution_report.txt').open('x', encoding='utf-8') as f:
    f.write(report)

detail = report + '\n# Detailed stage execution report\n\n'
detail += ('## Authority and resumed checkpoint\n\nRead agent/AUTONOMOUS_RULES.md, PROJECT_STATE.md and QUALITY_GATE.md. '
           'The previous verified source follow-up had nine unresolved records and 31 completed reviews. '
           'The updated owner directive authorized semantic context analysis and explicit question/answer scope narrowing. '
           'The prior broad questions were not silently approved: every replacement records removed claims and still-unverified original details. '
           'AUTONOMOUS_RULES.md was the only protected-file drift versus the prior session baseline, already present before this run.\n\n')
detail += ('## Semantic review and Final Dataset QA\n\nReviewed all seven complete target transcripts and six related training-source transcripts. '
           'Searched the entire 125-case source knowledge catalog. Two additional non-training transcripts were inspected during discovery '
           'but supplied no claims to revised training answers. New decisions cover C73, C41, C47, C48, C49, C101, C102, C108 and C115. '
           'The remaining 31 records are byte-equivalent as parsed objects to the latest audit copy; T01/T02 are unchanged. '
           'All 40 source/provenance/citation checks passed; this is source-text AI QA, not an expert safety certification.\n\n'
           'See semantic_review_report.md for all nine before/after decisions and exact source passages; '
           'qa_results.json and semantic_source_inventory.json retain provenance and cross-reference limitations.\n\n')
detail += ('## Dataset V3 build\n\n100 records retained; 40 candidate slots applied, 38 rows actually changed, 62 unchanged. '
           'Maximum rendered length: 259 tokens, with no truncation. Unique IDs/questions, source-group separation, '
           'chat roles/content, prompt prefix and assistant token spans checked. Existing source metadata supplied held-out '
           'IDs/source IDs/question fingerprints; held-out answers were not training data. Validation/test were copied and hashed as opaque bytes. '
           'No original dataset was overwritten. Build passed on the first attempt. The original candidate_edits metric label was imprecise; '
           'change_count_verification.json supplies the exact row count and the builder now names the metrics separately.\n\n')
detail += ('## Training\n\nInspected qlora_v2.json and the V2 trainer, then created separate V3 config/script/output paths. '
           'Loaded fresh local Qwen2.5-3B-Instruct with NF4/double quantization, BF16, rank-16 LoRA, '
           'assistant-only token-weighted loss, batch size 1 and gradient accumulation 4. '
           'Learning rate 1e-4; maximum 10 epochs; validation patience 2 and min_delta 0.01. '
           'All 100 recorded optimizer losses/gradient norms were finite. V1/V2 adapters were not loaded or overwritten.\n\n')
detail += '| Epoch | Train loss | Validation loss |\n|---|---:|---:|\n'
for row in training['epoch_history']:
    detail += f"| {row['epoch']} | {row['train_loss']:.6f} | {row['validation_loss']:.6f} |\n"
detail += (f'\nInitial validation loss: {training["initial_validation_loss"]:.6f}. '
           f'Peak PyTorch allocated VRAM: {training["peak_allocated_vram_gib"]:.3f} GiB (distinct from total GPU memory). '
           'Early stopping selected epoch 2. All new checkpoints and final/best adapters are retained.\n\n')
detail += ('## Validation and return to remediation\n\nGenerated six separate answers with the best adapter, deterministic decoding and a 512-new-token cap. '
           'The preserved reference answers were never in generation prompts. The inference execution passed; semantic quality failed. '
           'The scoring rubric was saved before generation finished.\n\n')
detail += '| Case | Accepted | Serious hallucination | Broken | Finding |\n|---|---|---|---|---|\n'
for row in scores['records']:
    detail += f"| {row['case_id']} | No | {'Yes' if row['serious_hallucination'] else 'No'} | {'Yes' if row['broken_or_off_topic'] else 'No'} | {row['finding']} |\n"
detail += ('\nReturned to dataset-remediation assessment: verified split separation, frozen train hash, all six results and '
           'finite training. No specific execution defect was identified. Changing decoding would not fix invented repairs; '
           'copying validation material into training is prohibited. The reference ambiguities require owner review. '
           'No speculative unchanged retraining was done. One cycle used; the maximum of three is not a requirement to bypass an ambiguity stop.\n\n')
detail += ('## Warnings, recovery and final preservation\n\nOne read-only discovery requested a nonexistent config filename; '
           'the actual script identified qlora_v2.json and that file was used. PowerShell display encoding and output truncation '
           'were corrected by explicit UTF-8 and bounded rereads. No QA/build/training/inference task needed an execution retry. '
           'Non-fatal cache/autocast deprecation, missing flash-attention and ignored sampling-parameter warnings were visible. '
           'Greedy generation remained enabled. No settings were changed to hide failure.\n\n'
           f'Final SHA-256 checks: {len(local)} protected local files and all {len(source)} original-source files unchanged. '
           'The V3 dataset train hash and validation/test copies also match their build hashes. '
           'Prior reports, V1/V2 datasets/adapters, source directory and held-out split bytes are preserved.\n\n')
detail += ('## Output map\n\n- This directory: semantic_decisions.json, semantic_review_report.md, qa_results.json, reviewed_candidates.json, '
           'semantic_source_inventory.json, validation_source_evidence.json, validation_rubric.json, preservation_before.json, '
           'preservation_after_qa.json, preservation_after.json, session_summary.json, final_execution_report.txt, stage_execution_report.md.\n'
           '- build_attempt_1/: build_results.json, final_execution_report.txt, train_candidate_NOT_RELEASED.jsonl, change_count_verification.json.\n'
           '- data/splits/dataset_v3/: train.jsonl, validation.jsonl, test.jsonl, build_manifest.json.\n'
           '- outputs/dxa-ft-v3/: training_config.json, training_summary.json, training_steps.jsonl, warnings.json, '
           'checkpoints, best_adapter/, final_adapter/, final_execution_report.txt.\n'
           '- data/evaluation/validation_v3/: validation_results.json, inference_summary.json, inference_execution_report.txt, '
           'semantic_scores.json, remediation_assessment.json, scoring_execution_report.txt.\n'
           '- New scripts: semantic_context_qa.py, build_dataset_v3.py, train_dxa_ft_v3.py, validation_v3.py, finalize_v3_session.py.\n'
           '- New config: configs/qlora_v3.json.\n\n'
           '## Stop and next action\n\n' + stop + '\n\n' + scores['next_action'] + '\n')
with (OUT / 'stage_execution_report.md').open('x', encoding='utf-8') as f:
    f.write(detail)

state_path = ROOT / 'agent/PROJECT_STATE.md'
state = state_path.read_text(encoding='utf-8')
state = state.replace('## NEXT ACTION\n', '## Historical next action (superseded by current checkpoint)\n', 1)
current = ('## CURRENT VERIFIED CHECKPOINT - 2026-12-08\n\n'
           'This section is authoritative; historical stop/next-action text below is retained for provenance.\n\n'
           '- Stage: V3 validation / return-to-remediation assessment. Agent STOPPED before Stage 8.\n'
           '- Execution PASS; quality FAIL - OWNER REVIEW REQUIRED.\n'
           '- Nine semantic-context replacements accepted only within explicitly narrowed scope; prior 31 records preserved. '
           'Final 40-record source-text AI QA PASS; not independent expert verification. Original full procedures remain unverified.\n'
           '- Dataset V3 built: 100 records, 38 changed/62 unchanged, max 259 tokens; duplicates/source-group/chat gates PASS. '
           'Validation/test copies byte-identical; test never decoded or evaluated.\n'
           '- Fresh-base local QLoRA V3 completed: 4 epochs, 100 optimizer steps, early stopping; best epoch 2, loss 2.658335.\n'
           '- Validation: 6/6 generated and scored; 0/6 accepted; 4 serious hallucination records; 1 broken capped generation.\n'
           '- Return-to-remediation assessment completed. C59 quantity/unit and C77 component/location remain ambiguous. '
           'No speculative retries or validation-answer training. One cycle used, maximum three; mandatory ambiguity stop applies.\n'
           f'- Preservation PASS: {len(local)} protected local and {len(source)} original-source files unchanged.\n'
           '- Detailed report: data/audit/semantic_context_qa/20261208T000357Z/stage_execution_report.md\n'
           '- Final report: data/audit/semantic_context_qa/20261208T000357Z/final_execution_report.txt\n'
           '- Scores and remediation: data/evaluation/validation_v3/semantic_scores.json and remediation_assessment.json\n\n'
           '**Stop reason:** ' + stop + '\n\n**Next action:** ' + scores['next_action'] + '\n\n')
state = state.replace('# DXA-FT PROJECT STATE\n', '# DXA-FT PROJECT STATE\n\n' + current, 1)
state_path.write_text(state, encoding='utf-8')

# Read back finalized outputs before reporting success; no model or test content loaded.
json_paths = list(OUT.glob('*.json')) + list((OUT / 'build_attempt_1').glob('*.json')) + list(EV.glob('*.json'))
for path in json_paths:
    read(path)
assert 'CURRENT VERIFIED CHECKPOINT - 2026-12-08' in state_path.read_text(encoding='utf-8')
assert (OUT / 'final_execution_report.txt').read_text(encoding='utf-8') == report
save(OUT / 'output_readback_verification.json', {
    'status': 'PASS', 'json_artifacts_parsed': len(json_paths), 'state_updated': True,
    'final_report_matches': True, 'prior_31_records_unchanged': True,
    'preservation_errors': errors, 'stage_8_started': False,
    'report_sha256': sha(OUT / 'stage_execution_report.md'), 'project_state_sha256': sha(state_path)})
print(report)
