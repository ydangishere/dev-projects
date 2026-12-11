"""Finalize only after completed validation; verify preservation and report stop."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from semantic_context_qa import ROOT, SOURCE, read, save, sha
from resume_owner_approved import RUN


def main():
    before=read(RUN/'preservation_before.json')
    local={name:sha(ROOT/name) for name in before['local']}
    source={p.relative_to(SOURCE).as_posix():sha(p) for p in sorted(SOURCE.rglob('*')) if p.is_file()}
    errors=[f'{scope}: {name}' for scope,after in [('local',local),('source',source)]
            for name in before[scope].keys()|after.keys() if before[scope].get(name)!=after.get(name)]
    save(RUN/'preservation_after.json',{'local':local,'source':source,'errors':errors})
    assert not errors,errors
    v4_baseline=RUN/'v4_artifact_preservation_before_v5_completion.json'
    v4_preserved=0
    if v4_baseline.exists():
        extra=read(v4_baseline)['local']
        assert all(sha(ROOT/name)==h for name,h in extra.items())
        v4_preserved=len(extra)
        save(RUN/'v4_artifact_preservation_after.json',{'status':'PASS','files':v4_preserved,'local':extra})
    owner=read(RUN/'owner_decision_verification.json')
    for r in owner['records'].values(): assert sha(ROOT/r['owner_file'])==r['sha256']
    assert sha(ROOT/'data/evaluation/validation_v3/semantic_scores.json')==owner['original_scores_preserved_sha256']
    versions=[]
    for v in [4,5]:
        scorepath=ROOT/f'data/evaluation/validation_v{v}/dual_semantic_scores.json'
        if not scorepath.exists(): continue
        training=read(ROOT/f'outputs/dxa-ft-v{v}/training_summary.json')
        build=read(ROOT/f'data/splits/dataset_v{v}/build_manifest.json')
        scores=read(scorepath)
        assert read(RUN/f'validation_v{v}.process.json')['returncode']==0
        if v==5:
            assert read(RUN/'training_v5.process.json')['returncode']==0
        evaluation=ROOT/f'data/evaluation/validation_v{v}'
        original={r['case_id']:r for r in read(evaluation/'validation_results.json')}
        clarified={r['case_id']:r for r in read(evaluation/'clarified_validation_results.json')}
        assert len(original)==len(clarified)==6 and original.keys()==clarified.keys()
        for cid in original.keys()-{'C59','C77'}:
            assert original[cid]['question']==clarified[cid]['question']
            assert original[cid]['fine_tuned_answer']==clarified[cid]['fine_tuned_answer']
        steps=[json.loads(l) for l in (ROOT/f'outputs/dxa-ft-v{v}/training_steps.jsonl').read_text(encoding='utf-8').splitlines()]
        assert training['execution_status']=='PASS' and build['quality_status']=='PASS'
        assert len(steps)==training['optimizer_steps']
        assert all(math.isfinite(s['loss']) and math.isfinite(s['gradient_norm']) for s in steps)
        assert sha(ROOT/f'data/splits/dataset_v{v}/train.jsonl')==build['train_sha256']
        for split in ['validation','test']:
            assert sha(ROOT/f'data/splits/dataset_v{v}/{split}.jsonl')==build['held_out_hashes'][split]
            assert sha(ROOT/f'data/splits/stage_7_4_2/{split}.jsonl')==build['held_out_hashes'][split]
        versions.append({'version':v,'build':build,'training':training,'scores':scores})
    assert versions
    latest=versions[-1]
    v=latest['version']
    passed=latest['scores']['quality_status']=='PASS'
    assert passed or v==5, 'Do not stop a failed V4 run while a supported third cycle remains.'
    cycles=v-2
    if passed:
        stop='The permitted validation gates passed, and the owner requires stopping before Stage 8. No Stage 8 action was executed.'
        next_action='Owner reviews the separately reported original and clarified results and decides whether to authorize Stage 8; six cases do not establish production readiness.'
    else:
        stop='V5 validation still fails the unchanged acceptance gate. All three permitted remediation cycles are used (V3, V4, V5). AUTONOMOUS_RULES.md limits remediation to three cycles, so another training cycle or Stage 8 would bypass the instructions.'
        next_action='Owner reviews the V4/V5 source-grounded failures and authorizes a new remediation plan or additional cycle budget before further training. Preserve held-out splits; do not copy validation answers into training. Stage 8 remains blocked.'
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(read(RUN/'checkpoint_verification.json')['started_at_utc'])).total_seconds()
    counts=latest['scores']['views']
    metrics='; '.join(f"{key}: {r['correct']}/6 accepted, {r['serious_hallucination_records']} serious hallucination records, {r['broken_or_off_topic_records']} broken/off-topic" for key,r in counts.items())
    quality='PASS - SIX-CASE PILOT ONLY' if passed else 'FAIL - OWNER REVIEW REQUIRED'
    corrected_records=sum(len(read(RUN/('training_remediation_v'+str(x['version'])+'.json'))) for x in versions)
    report='\n'.join([
        '========== FINAL EXECUTION REPORT ==========', 'Project: DXA-FT', 'Agent: Codex',
        f'Stage: Stage 7 / V{v} validation; stopped before Stage 8',
        'Task: Verify latest owner decisions; source-separated remediation, QA, build, local QLoRA and dual validation',
        'Execution status: PASS', 'Quality status: '+quality,
        'Agent status: STOPPED BEFORE STAGE 8',
        f'Processed: 2 owner decisions; 40 prior QA candidates per gate; {corrected_records} newly corrected training records; {len(versions)} versioned 100-record builds; 6 original + 6 clarified-view answers per model',
        f'Completed: {len(versions)} QA/build/training/scoring cycles; '+metrics,
        'Unresolved: '+('No failed cases in latest pilot; external expert verification absent' if passed else metrics),
        'Errors: 0 final QA/build/training/inference/preservation errors; 2 recovered errors (config discovery and finalizer syntax check); 1 diagnosed PowerShell warning/exit-status discrepancy',
        'Failure reason: '+('None in latest pilot gates' if passed else 'Generated technical claims remain unsupported or answers omit required source-supported steps; see per-case scores'),
        'Stop reason: '+stop, f'Remediation cycles: {cycles}/3 used; {3-cycles} remaining',
        f'Duration: {elapsed:.2f} seconds since resume verification; initial discovery excluded',
        f'Preservation: {len(local)} pre-existing local files and {len(source)} original-source files unchanged; {v4_preserved} completed V4 artifacts additionally preserved through V5; owner decisions unchanged; validation/test byte-identical; test never decoded/evaluated',
        'Output: '+RUN.relative_to(ROOT).as_posix()+'/; data/splits/dataset_v4/; outputs/dxa-ft-v4/; data/evaluation/validation_v4/'+('; corresponding V5 directories' if v==5 else ''),
        'Next action: '+next_action, '============================================',''])
    # Explicit x-mode prevents replacing any previously finalized run.
    with (RUN/'final_execution_report.txt').open('x',encoding='utf-8') as f:f.write(report)
    details=['# Detailed stage execution report','',report,
        '## Checkpoint and authorization','',
        'Read AUTONOMOUS_RULES.md, PROJECT_STATE.md and QUALITY_GATE.md. Carried forward completed V3 work. The latest rules referenced new owner decisions; .txt discovery found both even though the old verifier only lists newer .md/.json/.jsonl/.csv files. No prior model execution was repeated.',
        'C59-20261208-091529.txt supersedes previous C59 interpretations. 125cc is owner context; 9.5-10.5 retained without a verified unit and never generalized. C77-20261208-090843.txt permits limited cleaning advice but does not establish precise component/lubrication location. These decisions are evaluation only. Full original C59/C77 transcripts were cross-checked; approval is not independent expert verification.',
        '', '## Source-separated remediation and QA','',
        'V4 corrects C55/C70/C82/C99/C103 using five complete training-source transcripts. Distinguishes inventory from mandatory fitting, task context from diagnosis, specific examples from universal compatibility, and two-wrench comparison from calibration. Removes unresolved saw-blade orientation instructions. Five records changed; 95 retained exactly.',
        'The original 40 QA decisions were carried forward and all actual cited passages/hashes revalidated; T01/T02 remain exact. Explicit manual AI review inputs, complete source context, before/after text, excluded specifications and exact quotes are saved. Quote matching is an integrity check, not independent technical verification.',
        'All build gates retain 100 records, matching source-group membership, unique normalized questions/records, unchanged held-out bytes, correct chat roles/template and assistant prefix, and <=512 tokens without truncation. Source/ID separation uses archived metadata, not held-out answers. Test files were only hashed/copied as opaque bytes.',
        '', '## Training and evaluation','',
        'Fresh local Qwen2.5-3B-Instruct with QLoRA for each new version, unchanged V3 hyperparameters, validation-loss early stopping against the frozen original validation references. Owner clarifications never enter gradient training or replace those frozen loss references. Existing adapters never loaded for training or overwritten. Finite losses and gradients checked each step. GPU memory monitored. Training quality is reported separately from execution success.',
        'Original six validation prompts generated with greedy decoding and 512-token cap. Two additional owner-clarified C59/C77 prompts generated; four identical prompts reused deterministic original outputs. Prompts include only unchanged system instruction plus question. No retrieval, answer injection, prompt examples, paid API or held-out test. Original and clarified semantic scores are separate; original V3 scores and all splits preserved.',
        '', '| Version | Epochs / steps | Best epoch / loss | Original accepted / serious / broken | Clarified accepted / serious / broken |',
        '|---|---|---|---|---|']
    for item in versions:
        t=item['training']; s=item['scores']['views']; a=s['original']; b=s['clarified']
        details.append(f"| V{item['version']} | {t['epochs_completed']} / {t['optimizer_steps']} | {t['best_epoch']} / {t['best_validation_loss']:.6f} | {a['correct']}/6 / {a['serious_hallucination_records']} / {a['broken_or_off_topic_records']} | {b['correct']}/6 / {b['serious_hallucination_records']} / {b['broken_or_off_topic_records']} |")
    if v==5:
        details+=['','V5 followed failed V4 scoring and a guarded return to remediation. Six additional training-only records corrected: C56/C57/C75/C109/C111/C119, using four complete original transcripts. Clarifies visual measurement limits, distinguishes an interference check from a diagnosis, scopes machining/build choices, and removes an unsupported clutch-plate interpretation and vague grinding prescription. Prior five V4 corrections preserved; 94 V4 records unchanged. Cycle 3 is the last authorized cycle.']
    for item in versions:
        details+=['',f"## V{item['version']} semantic findings",'']
        for view,score in item['scores']['views'].items():
            details+=['### '+view,'']
            for r in score['records']: details.append(f"- {r['case_id']}: accepted={r['correct']}; serious={r['serious_hallucination']}; broken={r['broken_or_off_topic']}. {r['finding']}")
    details+=['','## Execution recovery and limitations','',
        'One discovery command requested nonexistent configs/train_v3.json; inspected runner and read configs/qlora_v3.json successfully. The finalizer initially failed a syntax check because Python 3.10 forbids backslashes inside f-string expressions; computed the count separately and repeated the syntax check. An exploratory PowerShell stdin query containing Vietnamese literals returned no matches due to encoding; discarded that result and inspected records by ASCII IDs with UTF-8 output. No semantic or quality conclusion uses that query. Actual QA/build gates and training/inference executions supply the results.',
        'V4 training shell returned 1 after PowerShell classified a dependency warning as NativeCommandError. Native Python exit code was not separately captured for that run. The complete log ends in PYTHON EXECUTION STATUS: PASS, summary records zero errors, all 100 steps/gradients are finite, and best/final adapter files exist. No training was repeated. Subsequent inference and V5 training use run_logged_local.py to capture native exit codes and combined output directly. See training_v4_shell_discrepancy.json.',
        'No completed V1/V2/V3 QA, training or inference was repeated. New QA passes reuse unchanged semantic reviews with integrity revalidation. AI source review and owner approval are not independent expert verification. No original videos/audio were viewed. No RAG, paid APIs, unrelated project writes, deletions, security changes or Stage 8 actions.',
        '', '## Stop and next action','',stop,'',next_action,'']
    with (RUN/'stage_execution_report.md').open('x',encoding='utf-8') as f:f.write('\n'.join(details))
    save(RUN/'session_summary.json',{'execution_status':'PASS','quality_status':quality,'latest_version':v,
         'cycles_used':cycles,'maximum_cycles':3,'original_and_clarified_scores':counts,
         'stop_reason':stop,'next_action':next_action,'duration_seconds':elapsed,
         'preserved_local_files':len(local),'preserved_source_files':len(source),'stage_8_started':False})
    statepath=ROOT/'agent/PROJECT_STATE.md'
    state=statepath.read_text(encoding='utf-8')
    with (RUN/'PROJECT_STATE_before_finalization.md').open('x',encoding='utf-8') as f:f.write(state)
    start=state.index('## CURRENT VERIFIED CONTINUATION')
    end=state.index('## Historical V3 checkpoint')
    entry='\n'.join(['## CURRENT VERIFIED CHECKPOINT - OWNER-APPROVED CONTINUATION','',
        'This section is authoritative; older checkpoints below are historical.', '',
        f'- Stage 7 / V{v} dual validation complete. Execution PASS; quality {quality}. STOPPED before Stage 8.',
        '- Latest C59/C77 owner decisions verified and recorded in versioned evaluation_clarifications_v1.json. Evaluation-only, limited scope; C59 unit and C77 lubrication point remain unverified and were not invented.',
        '- V4 source-separated QA/build PASS: 5 corrected records, 100 total, maximum 259 tokens; T01/T02 preserved.',
        ('- V5 source-separated QA/build PASS: 6 additional corrected records, 100 total; prior V4 edits preserved.' if v==5 else '- V5 not executed.'),
        '- Latest validation: '+metrics+'.',
        f'- Remediation cycles used: {cycles}/3. Remaining: {3-cycles}.',
        f'- Preservation PASS: {len(local)} pre-existing local files and {len(source)} source files unchanged; validation/test preserved byte-for-byte; test not decoded or evaluated.',
        '- Detailed report and final report: '+RUN.relative_to(ROOT).as_posix()+'/.',
        '- All original V3 scores remain unchanged; separate current original/clarified scores: '+f'data/evaluation/validation_v{v}/dual_semantic_scores.json.',
        '', '**Stop reason:** '+stop,'','**Next action:** '+next_action,'',report,''])
    statepath.write_text(state[:start]+entry+'\n'+state[end:],encoding='utf-8')
    for p in RUN.glob('*.json'): read(p)
    assert (RUN/'final_execution_report.txt').read_text(encoding='utf-8')==report
    assert report in (RUN/'stage_execution_report.md').read_text(encoding='utf-8')
    assert stop in statepath.read_text(encoding='utf-8')
    save(RUN/'output_readback_verification.json',{'status':'PASS','state_updated':True,'reports_match':True,
         'state_sha256':sha(statepath),'report_sha256':sha(RUN/'final_execution_report.txt'),'stage_8_started':False})
    print(report)


if __name__=='__main__':main()
