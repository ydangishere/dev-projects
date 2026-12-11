"""Package the blocked resume assessment; preserve all existing model/data files."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from verify_resume_checkpoint import ROOT, SOURCE, PRIOR, read, sha, save

out = (ROOT / sys.argv[1]).resolve()
assert out.is_relative_to(ROOT / 'data/audit/resume_checkpoint')
verification = read(out / 'checkpoint_verification.json')
before = read(out / 'preservation_before.json')
assert all(verification['checks'].values())
assert verification['prior_checkpoint_drift']['source'] == []
assert verification['prior_checkpoint_drift']['local'] == ['agent/AUTONOMOUS_RULES.md']
scores = read(ROOT / 'data/evaluation/validation_v3/semantic_scores.json')
evidence = read(PRIOR / 'validation_source_evidence.json')
questions = {
    'C59': 'Identify the measured physical quantity and gauge unit from original visual evidence or qualified documentation. Explain the transcript terminology and whether its numeric range is specific to the demonstrated engine. Supply source/time references; do not infer units from the number alone.',
    'C77': 'Identify the exact brake/lever component and referenced surface at [38]-[74]. Resolve the corrupted wording and state what cleaning or lubrication, if any, the original demonstration actually supports, including the precise application location. Supply source/time references; do not guess from the transcript.'
}
packet = ['# C59 / C77 qualified-review packet', '',
          'Status: OWNER_REVIEW_REQUIRED. Evaluation evidence only; never training input.', '',
          'This packet carries forward the existing findings. It is not a new semantic approval or a replacement validation split.', '',
          'The entire original-source inventory matches the prior checkpoint. The two transcripts below match the source hashes used for the existing evaluation.', '']
decisions = []
for row in evidence['records']:
    case = row['case_id']
    if case not in questions:
        continue
    issue = next(x['issue'] for x in scores['reference_ambiguities'] if x['case_id'] == case)
    packet += [f'## {case}', '', f'Source: `{row["source_path"]}`', '',
               f'SHA-256: `{row["source_sha256"]}`', '', f'Existing unresolved finding: {issue}', '',
               'Required reviewer decision: ' + questions[case], '',
               'Complete transcript (verbatim, including transcription errors):', '',
               '```text', row['full_transcript'].rstrip(), '```', '',
               'Reviewer: PENDING. Interpretation: PENDING. Evidence and timestamps: PENDING. Approved scope: PENDING.', '']
    decisions.append({'case_id': case, 'status': 'OWNER_REVIEW_REQUIRED', 'source_path': row['source_path'],
                      'source_sha256': row['source_sha256'], 'issue': issue,
                      'requested_decision': questions[case], 'reviewer': None,
                      'approved_interpretation': None, 'supporting_evidence': [],
                      'training_use_allowed': False})
packet += ['## After review', '',
           'Record reviewer identity, precise interpretation, evidence locator, and limits in a new versioned decision artifact. Preserve the original validation/test files. Any evaluation clarification must remain separately traceable; do not replace references silently.', '',
           'Resolving these two ambiguities does not reverse the six failed validation scores. Identify a source-separated training correction, run Final Dataset QA and build gates, then consider a new versioned training/validation cycle. Maximum three remediation cycles; one already used. Stage 8 stays blocked.', '']
with (out / 'owner_review_packet.md').open('x', encoding='utf-8') as f:
    f.write('\n'.join(packet))
save(out / 'pending_review_decisions.json', {'status': 'PENDING - NOT APPROVED', 'records': decisions})

after = {'local': {name: sha(ROOT / name) for name in before['local']},
         'source': {p.relative_to(SOURCE).as_posix(): sha(p) for p in sorted(SOURCE.rglob('*')) if p.is_file()}}
errors = [f'{scope}: {name}' for scope in ['local', 'source']
          for name in before[scope].keys() | after[scope].keys()
          if before[scope].get(name) != after[scope].get(name)]
save(out / 'preservation_after.json', {**after, 'errors': errors})
assert not errors, errors
elapsed = round((datetime.now(timezone.utc) - datetime.fromisoformat(verification['started_at_utc'])).total_seconds(), 2)
relative = out.relative_to(ROOT).as_posix()
stop = ('No new source evidence or qualified technical decision was found in the inspected project artifacts. '
        'C59 measurement quantity/unit and C77 component/location remain ambiguous. '
        'agent/QUALITY_GATE.md requires: "Stop for owner review if evidence is ambiguous." '
        'The existing V3 quality failure remains; further automatic correction would require unsupported assumptions. Stage 8 was not started.')
next_action = ('Owner/qualified reviewer completes the C59/C77 evidence-backed decisions in the new review packet. '
               'Then identify source-separated dataset remediation and rerun QA/build gates before a new versioned training cycle; '
               'preserve validation/test bytes and never train on their answers. Clarification alone does not establish validation PASS.')
report = '\n'.join([
    '========== FINAL EXECUTION REPORT ==========', 'Project: DXA-FT', 'Agent: Codex',
    'Stage: V3 validation / blocked-remediation checkpoint verification',
    'Task: Verify resumability, detect new evidence, package unresolved technical review',
    'Execution status: PASS', 'Quality status: FAIL - OWNER REVIEW REQUIRED (existing validation result)',
    'Agent status: STOPPED AT QUALITY GATE BEFORE STAGE 8',
    f'Processed: 9 checkpoint checks; {len(before["local"])} protected local files; {len(before["source"])} original-source files; 2 blocker dossiers',
    'Completed: 9/9 checkpoint checks passed; 2 review dossiers packaged; state/report updated; 0 new technical resolutions',
    'Unresolved: C59/C77 technical ambiguities; existing 6 validation failures (0/6 accepted, 4 serious hallucination records, 1 broken generation)',
    'Errors: 0 verification/preservation errors; 1 recovered discovery command error (PowerShell rg wildcard), corrected by explicit paths',
    'Failure reason: Quality gate remains failed; no new admissible resolution',
    'Stop reason: ' + stop,
    f'Duration: {elapsed} seconds from checkpoint verification start through packaging; initial inspection excluded',
    'Preservation: All protected local/source files unchanged during this task; validation/test hashed as opaque bytes; no model loading or training',
    'Checkpoint drift: AUTONOMOUS_RULES.md changed before this run; current instructions read and followed; no source-file drift',
    'Output: ' + relative + '/; scripts/verify_resume_checkpoint.py; scripts/report_resume_checkpoint.py; agent/PROJECT_STATE.md',
    'Next action: ' + next_action,
    '============================================', ''])
with (out / 'final_execution_report.txt').open('x', encoding='utf-8') as f:
    f.write(report)
details = '\n'.join([
    '# Detailed stage execution report', '', report,
    '## Resumed checkpoint and scope', '',
    'Read all three required agent files, the latest stage report, semantic scores, remediation assessment, manifest and preservation metadata. The earlier nine narrowed QA cases, all-40 QA, V3 build/training and six-case validation were already completed. These tasks were not repeated.', '',
    '## Execution and evidence', '',
    'Executed scripts/verify_resume_checkpoint.py using .venv-ft/Scripts/python.exe. It verifies nine integrity/metric conditions, inventories original sources read-only, hashes existing V3 artifacts and compares the prior preservation checkpoint. All nine checks passed. No source file was added, removed or changed relative to the prior inventory. C59/C77 source hashes still match the evaluation evidence.', '',
    'Inspected files newer than the prior session end: current rules/state and the prior session finalization/readback artifacts. Their contents contain no new qualified C59/C77 approval. File timestamps are discovery hints, not proof of technical approval. No decision was inferred from the general request to resume.', '',
    'The sole prior protected-file drift is agent/AUTONOMOUS_RULES.md, present before verification. Its current directives preserve the ambiguity stop and authorize narrowing the original nine cases only; those cases were already handled. No policy file was changed in this task.', '',
    'Reused the two previously collected complete transcripts in a focused owner packet, with original source hashes, unresolved questions and explicitly empty decision fields. No new technical interpretation, numerical unit, component identity, lubricant location or safety claim was fabricated.', '',
    '## Verification and limitations', '',
    f'Second SHA-256 pass confirms {len(before["local"])} protected local files and {len(before["source"])} original-source files unchanged during the task. The five train/held-out hash checks passed. The held-out test was never decoded or evaluated. No paid API, remote retrieval, RAG, model loading, new dataset release or Stage 8.', '',
    'Scores were checked for internal consistency, not regenerated or regraded: 0/6 correct, four serious hallucination records and one broken generation. AI source review is not independent expert verification. No new remediation/training cycle was consumed; the existing assessment records one used out of a maximum of three. The mandatory ambiguity stop takes precedence over optional retries.', '',
    'Discovery encountered one Windows rg wildcard error, recovered using explicit paths; initial verbose output was truncated and the needed values were reread with bounded UTF-8 Python output. Both new scripts executed on their first attempt.', '',
    '## State maintenance', '',
    'Added this resume verification to the authoritative checkpoint. Relabeled the stale historical remaining-task list so it cannot be mistaken for instructions to rebuild V3. Retained prior reports and historical text.', '',
    '## Stop reason and next action', '', stop, '', next_action, ''])
with (out / 'stage_execution_report.md').open('x', encoding='utf-8') as f:
    f.write(details)
state_path = ROOT / 'agent/PROJECT_STATE.md'
state = state_path.read_text(encoding='utf-8')
save(out / 'state_before_metadata.json', {'sha256': sha(state_path)})
with (out / 'PROJECT_STATE_before.md').open('x', encoding='utf-8') as f:
    f.write(state)
state = state.replace('## Remaining tasks\n', '## Historical remaining tasks (superseded; V3 build/training/validation completed)\n', 1)
marker = '## Historical state'
assert marker in state
entry = '\n'.join(['## Latest resume verification - ' + datetime.now(timezone.utc).strftime('%Y-%m-%d'), '',
    'Authoritative continuation: the current V3 checkpoint above remains valid. No completed QA/build/training/validation was repeated.', '',
    f'- Verification PASS: 9/9 checks; {len(before["local"])} local protected files and {len(before["source"])} source files preserved during this task.',
    '- No new source evidence or qualified C59/C77 decision found in inspected project artifacts. Source inventory matches prior checkpoint.',
    '- Existing quality FAIL remains: 0/6 accepted; four serious hallucination records; one broken generation. Two technical ambiguities remain unresolved.',
    '- New remediation cycles: 0. Existing cycles used: 1 of maximum 3. Mandatory ambiguity stop applies.',
    '- Test files hashed only; no retraining, split modification or Stage 8.',
    '- Reports and owner packet: ' + relative + '/', '',
    '**Stop reason:** ' + stop, '', '**Next action:** ' + next_action, '', report, ''])
state_path.write_text(state.replace(marker, entry + '\n' + marker, 1), encoding='utf-8')
save(out / 'session_summary.json', {'execution_status': 'PASS', 'quality_status': 'FAIL - OWNER REVIEW REQUIRED',
     'stop_reason': stop, 'next_action': next_action, 'duration_seconds': elapsed,
     'duration_scope': 'checkpoint verification start through packaging; initial inspection excluded',
     'new_technical_resolutions': 0, 'new_remediation_cycles': 0, 'stage_8_started': False})
# Read back every new JSON document and the required state/report artifacts.
json_count = 0
for path in out.glob('*.json'):
    read(path)
    json_count += 1
assert relative in state_path.read_text(encoding='utf-8')
assert (out / 'final_execution_report.txt').read_text(encoding='utf-8') == report
assert report in (out / 'stage_execution_report.md').read_text(encoding='utf-8')
save(out / 'output_readback_verification.json', {'status': 'PASS', 'json_artifacts_parsed': json_count,
     'state_updated': True, 'report_matches': True, 'stage_8_started': False,
     'project_state_sha256': sha(state_path), 'final_report_sha256': sha(out / 'final_execution_report.txt')})
print(report)
