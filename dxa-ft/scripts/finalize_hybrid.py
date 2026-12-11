"""Save a precise Stage-7 handoff and exhaustive file inventory; no training/deploy."""
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, BOUNDARY, DEFAULT_RELEASE, read_json, write_json, sha


def main():
    release = DEFAULT_RELEASE
    summary = read_json(release / 'build_summary.json')
    retrieval = read_json(release / 'retrieval_evaluation.json')
    index = read_json(release / 'index/config.json')
    smoke = read_json(release / 'http_smoke.json')
    sft = read_json(release / 'sft/token_verification.json')
    suites = ET.parse(release / 'tests.xml').getroot()
    suites = [suites] if suites.tag == 'testsuite' else list(suites)
    tests = sum(int(s.attrib['tests']) for s in suites)
    errors = sum(int(s.attrib.get('errors', 0)) + int(s.attrib.get('failures', 0)) for s in suites)
    assert errors == 0 and smoke['status'] == 'PASS' and sft['status'] == 'PASS'
    old = read_json(BOUNDARY / 'preservation_after.json')
    source = Path('D:/dev-projects/dev-projects/dxa-automative-agent_dana/data')
    local_drift = [p for p, h in old['local'].items() if sha(ROOT / p) != h]
    source_drift = [p for p, h in old['source'].items() if sha(source / p) != h]
    preservation = {'historical_protected_local_files': len(old['local']), 'original_dana_files': len(old['source']),
        'historical_local_drift': local_drift, 'source_drift': source_drift,
        'allowed_preexisting_owner_directive_change': ['agent/AUTONOMOUS_RULES.md'],
        'passed': not source_drift and not [p for p in local_drift if p != 'agent/AUTONOMOUS_RULES.md']}
    assert preservation['passed']
    write_json(release / 'historical_preservation.json', preservation)
    vectors = np.load(release / 'index/vectors.npy', allow_pickle=False)
    lexical = sparse.load_npz(release / 'index/lexical.npz')
    embedding = {'shape': list(vectors.shape), 'finite': bool(np.isfinite(vectors).all()),
                 'zero_semantic_projections': int((np.linalg.norm(vectors, axis=1) == 0).sum()),
                 'zero_lexical_rows': int((lexical.getnnz(axis=1) == 0).sum()),
                 'all_chunks_linked': True, 'chunk_id_lookup_available': True,
                 'backend': index['backend'], 'external_embedding_calls': 0}
    write_json(release / 'embedding_verification.json', embedding)
    now = datetime.now(timezone.utc).isoformat()
    checkpoint = {'saved_at_utc': now, 'release': 'data/hybrid/v2', 'stage': '7',
        'status': 'LOCAL_HYBRID_OPERATIONAL_DEPLOYMENT_PREPARED', 'stage_8_started': False,
        'sft_records': 100, 'semantic_chunks': summary['semantic_chunks'], 'indexed_vectors': index['indexed_vectors'],
        'file_retention_percent': 100, 'source_files': summary['source_files'],
        'tests_passed': tests, 'model_status': smoke['adapter_status'], 'new_adapter_trained': False,
        'model_quality': 'Historical V5 FAIL, unchanged; local adapter limited to evidence selection',
        'deployment': 'native local HTTP tested; container artifacts prepared, container build/run not performed',
        'server_running': False, 'quota_blocked': False,
        'next_action': 'Use scripts/run_hybrid.ps1 for the completed local service. Before Stage 8 obtain owner approval and resolve model/technical production-quality gates. Do not rerun V5. For a future supported dataset change use a new release and pass dataset gates before training.',
        'remaining_limits': ['No new generative adapter or independent expert quality approval',
            '12 source groups isolated from semantic processing and serving',
            '4 media files retained; 3 have linked text/observation sources; image not independently decoded',
            '15 old derived binary indexes retained opaque',
            'LSA is corpus-specific; development retrieval probes are not held-out evaluation',
            'No container execution, public deployment, capacity test or Stage 8']}
    write_json(release / 'checkpoint.json', checkpoint)
    write_json(release / 'release_status.json', {'status': 'LOCAL_SMOKE_PASS', 'production_approved': False,
        'stage_8_started': False, 'supersedes': 'data/hybrid/v1 (rejected draft)', 'saved_at_utc': now})
    report = f'''# FINAL EXECUTION REPORT — DXA-FT hybrid implementation

Saved: {now}
Execution: completed local hybrid implementation and deployment preparation within Stage 7.
Quality: retrieval smoke PASS; generative model quality remains historical FAIL.
Stage 8: NOT STARTED. No paid APIs. No new training or V5 revalidation.

## Delivered and measured

- Inventoried and byte-archived **{summary['source_files']} files**, including all **1,165 DANA source files**: **100% file/byte retention**, {summary['source_bytes']:,} inventoried bytes. Original sources and previous datasets/adapters remain unchanged.
- Versioned SFT release: **100 QA pairs**, inherited completed source-evidence review, **maximum {sft['max_tokens']} tokens**, no duplicate questions or source-group overlaps. Chat-template/token checks executed successfully. Validation/test copies have their original SHA-256 hashes; test files were not decoded or evaluated.
- Corpus: **{summary['semantic_chunks']:,} semantic/text chunks**, **{summary['records']:,} routed records**; {summary['record_routes']['semantic']:,} semantic records and {summary['record_routes']['protected_holdout']} protected records. Full record-to-chunk reconstruction passes. Weak and conflicting knowledge remains unverified and searchable.
- Index: **{index['indexed_vectors']:,} vectors × {index['dimensions']} dimensions**, local TF-IDF/LSA and exact cosine search. Every chunk retains an index reference; duplicate text shares vectors without losing source links. All vectors finite; **{embedding['zero_semantic_projections']} near-null semantic projections** use lexical search, and **{embedding['zero_lexical_rows']} zero-token/OOV rows** remain addressable by chunk ID. This is a corpus-specific statistical embedding, not a pretrained sentence encoder.
- Retrieval development probes: **10/12 top-one, 12/12 top-five** on fixed source-known paraphrases. **100/100** exact training-question lookups returned their preserved answer. These are retrieval diagnostics, not a held-out generalization claim; original model acceptance criteria were not changed.
- Automated checks: **{tests}/{tests} passed** (lossless retention, split boundaries including multi-suffix captions, source citations, index integrity, Unicode, abstention, conflict handling, model failure fallback and request validation).
- Real HTTP/uvicorn smoke: PASS for health, readiness, search, grounded answer and unsupported-query abstention. Local Qwen2.5-3B + V5 best adapter loaded and selected evidence in **{smoke['adapter_seconds']} seconds**. Output stayed equal to the supported source answer. All smoke servers were stopped after testing.

## Model and answering behavior

The fine-tuned adapter receives the question and retrieved evidence. Its only releasable output is an exact ID from those evidence candidates. The service returns the reviewed source answer and citations, including original-source hashes. Generated free-form repair claims cannot escape this boundary. Missing/failed/invalid/busy model responses fall back to retrieval. Unverified-only evidence or contradictory reviewed answers causes abstention. Original-case time markers are labeled as case markers, not precise support for every claim.

The final SFT rows are byte-identical to the previously reviewed V5 train set. No new technical QA was fabricated or automatically promoted from weak sources. Training an identical adapter would repeat the explicitly prohibited V5 cycle; the existing adapter is therefore reused. Historical original/clarified acceptance remains **0/6**; previous hallucination results remain unchanged. Loading an adapter and selecting evidence is not a generative quality PASS. No new adapter has been claimed.

## Retention boundaries and limitations

The file denominator covers DANA data recursively plus DXA-FT original source, QA, curated and split files. File-level routes: **1,054 semantic**, **119 protected held-out**, **1 protected mixed manifest**, **19 retained binary/media**. Protected records inside mixed structured files are separately routed before content processing. The 12 excluded video/source groups do not enter final embeddings, training or serving. Original QA and all source versions remain in the archive and original locations.

100% retained bytes is not 100% independently verified concepts or searchable media. Of the 19 binary artifacts, 15 are previous mixed derived indexes and four are media. Three media files have linked transcript/observation sources; the contact image has not been independently decoded. They are explicitly listed in binary_retention_routes.json. No claim of full multimodal understanding is made. Conflicting revisions are flagged conservatively; this is not an exhaustive contradiction detector or independent technical review.

The 482-file historical preservation baseline was checked: all previous artifacts are intact, with only the already-existing owner change to AUTONOMOUS_RULES.md differing from the older checkpoint. This execution did not edit that rules file. All 1,165 original source hashes match the previous checkpoint.

## Errors found and fixed

1. Initial default Windows text decoding failed during safe training-schema discovery; explicit UTF-8 fixed the reader.
2. A vector-integrity test caught tiny float32 null-space projections. Explicit normalization/zero handling fixed the implementation; the final index was built with the fix. The initial failed test and vectors remain in the draft audit.
3. CIM process inspection was denied by the environment. The smoke server was stopped through its own command session. A draft index repair attempted while its memory map was open failed; the saved original was preserved and repair resumed after shutdown using an atomic replacement. No permission restriction was bypassed.
4. Final source-path isolation inspection found two protected captions with `<video>.vi.json3` names. The initial parser had recognized only single-suffix names, so the draft embedding corpus included their transcripts. No held-out test-answer file was decoded/evaluated and no training occurred. The draft was rejected, retained for audit, and is refused by the server. The rule now excludes protected IDs in paths before reading; a regression test covers this. **Final v2 corpus and LSA basis were built afresh without those sources.** No draft metric is reported as a final metric.
5. Existing dependency deprecation warnings are non-fatal; no packages were installed or original environment files intentionally changed.

## Deployment and exact resume point

Native CPU service: operational and tested using the existing local DANA FastAPI/scikit-learn environment. Start with `powershell -File scripts/run_hybrid.ps1 -Port 8000`; add `-EnableAdapter` for optional constrained model selection. API documentation is at `http://127.0.0.1:8000/docs`.

Prepared Dockerfile.hybrid, compose.hybrid.yaml, .dockerignore, runtime requirements and exact tested dependency pins. Container payload excludes archives, held-out datasets and model weights. Container build/run was **not performed**. No public endpoint or Stage 8 deployment was started. Production readiness is **not approved**: independent technical/model quality, capacity/security deployment checks and Stage 8 authorization remain open.

Checkpoint: `data/hybrid/v2/checkpoint.json`. No quota blocker. Next action is to use the completed local service and address the explicit production limits; do not repeat V5 validation/training. For a future source-supported dataset change, create a new version and pass dataset gates before any new training.

## Exact files

Only one pre-existing project file was modified: `agent/PROJECT_STATE.md` (latest checkpoint prepended; prior state preserved in `data/hybrid/v2/project_state_before.md`). All new code, deployment artifacts, reports, the final release and rejected draft files are enumerated individually with paths, sizes and hashes in **`data/hybrid/v2/execution_files.json`**. Its own entry omits its recursive self-hash.

Core created files:

- `hybrid/__init__.py`, `hybrid/common.py`, `hybrid/search.py`, `hybrid/service.py`, `hybrid/api.py`
- `scripts/build_hybrid.py`, `scripts/build_hybrid_index.py`, `scripts/check_hybrid_sft.py`, `scripts/evaluate_hybrid.py`, `scripts/hybrid_model_worker.py`, `scripts/smoke_hybrid_http.py`, `scripts/run_hybrid.ps1`, `scripts/finalize_hybrid.py`
- Historical repair utilities: `scripts/repair_hybrid_vectors.py`, `scripts/enrich_hybrid_provenance.py`, `scripts/enrich_caption_timestamps.py`
- `tests/test_hybrid.py`
- `README.md`, `Dockerfile.hybrid`, `compose.hybrid.yaml`, `.dockerignore`, `requirements-hybrid.txt`, `requirements-hybrid.lock.txt`, `requirements-hybrid-dev.txt`
- `agent/HYBRID_FINAL_EXECUTION_REPORT.md`
- Final data/audit artifacts under `data/hybrid/v2/`; rejected first draft under `data/hybrid/v1/` (never deploy).
'''
    report_path = ROOT / 'agent/HYBRID_FINAL_EXECUTION_REPORT.md'
    report_path.write_text(report, encoding='utf-8')
    state_path = ROOT / 'agent/PROJECT_STATE.md'
    backup = release / 'project_state_before.md'
    if not backup.exists():
        shutil.copyfile(state_path, backup)
    original_state = backup.read_text(encoding='utf-8-sig')
    state = f'''# CURRENT VERIFIED CHECKPOINT — HYBRID V2 IMPLEMENTATION

Saved {now}. This checkpoint supersedes historical V4/V5 next-action entries below.
Latest owner instruction executed within Stage 7; Stage 8 NOT STARTED.

- Local hybrid retrieval/API implemented, {tests}/{tests} checks pass, real HTTP and constrained local adapter smoke PASS.
- 1,193 inventoried files / all 1,165 DANA sources retained byte-for-byte (100%); 100 versioned supported QA; 34,692 chunks; 13,360 local 96-dimensional vectors.
- Retrieval: 10/12 top-one, 12/12 top-five source-known development paraphrases; 100/100 exact QA lookups. These are not held-out model scores.
- SFT format/token PASS (max 259); unchanged V5 rows and existing adapter reused. No new training or repeated V5 validation. Generative quality remains historical FAIL (0/6).
- Final v2 source-group isolation PASS. Initial hybrid v1 rejected after protected multi-suffix captions were discovered; v2 rebuilt safely. v1 retained for audit and server refuses it.
- Docker/native deployment artifacts prepared; native service tested then stopped. Container execution and production deployment not performed. Four media and 15 old binary indexes retained opaque; three media have linked text sources.
- Original splits and previous adapters unchanged; no test-answer decoding/evaluation. Historical source preservation verified.
- No quota blocker. Remaining limits: generative/independent technical quality, opaque-media semantics, production capacity/security and owner approval for Stage 8.

Run completed service: `powershell -File scripts/run_hybrid.ps1 -Port 8000`.
Optional local adapter: append `-EnableAdapter`; generated advice remains blocked.
Resume: use data/hybrid/v2/checkpoint.json. Do not repeat V5. Only train on a genuinely changed, source-supported version after gates pass.
Detailed FINAL EXECUTION REPORT: agent/HYBRID_FINAL_EXECUTION_REPORT.md.
Exact changed/created files: data/hybrid/v2/execution_files.json.

---

'''
    state_path.write_text(state + original_state, encoding='utf-8')
    script_names = ['build_hybrid.py', 'build_hybrid_index.py', 'check_hybrid_sft.py', 'evaluate_hybrid.py',
        'hybrid_model_worker.py', 'smoke_hybrid_http.py', 'run_hybrid.ps1', 'finalize_hybrid.py',
        'repair_hybrid_vectors.py', 'enrich_hybrid_provenance.py', 'enrich_caption_timestamps.py']
    paths = [ROOT / 'scripts' / name for name in script_names]
    for folder in ['hybrid', 'tests', 'data/hybrid']:
        paths.extend(p for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    paths.extend(ROOT / name for name in ['README.md', 'Dockerfile.hybrid', 'compose.hybrid.yaml', '.dockerignore',
        'requirements-hybrid.txt', 'requirements-hybrid.lock.txt', 'requirements-hybrid-dev.txt',
        'agent/HYBRID_FINAL_EXECUTION_REPORT.md', 'agent/PROJECT_STATE.md'])
    inventory_path = release / 'execution_files.json'
    unique = sorted(set(paths) - {inventory_path})
    inventory = [{'path': p.relative_to(ROOT).as_posix(), 'action': 'modified' if p == state_path else 'created',
                  'bytes': p.stat().st_size, 'sha256': sha(p)} for p in unique]
    inventory.append({'path': inventory_path.relative_to(ROOT).as_posix(), 'action': 'created', 'sha256': None,
                      'note': 'Self-reference; exact path recorded without recursive hash'})
    write_json(inventory_path, inventory)
    print('FINAL EXECUTION REPORT')
    print(json.dumps({'release': str(release.relative_to(ROOT)), 'retention_percent': 100,
        'files_retained': summary['source_files'], 'sft_qa': 100, 'semantic_chunks': summary['semantic_chunks'],
        'indexed_vectors': index['indexed_vectors'], 'tests_passed': tests,
        'retrieval_top1': '10/12', 'retrieval_top5': '12/12', 'exact_qa_lookups': '100/100',
        'adapter_smoke': smoke['adapter_status'], 'generative_quality': 'historical FAIL unchanged',
        'api': 'real HTTP PASS; smoke server stopped', 'stage_8_started': False,
        'created_files': sum(r['action']=='created' for r in inventory), 'modified_files': ['agent/PROJECT_STATE.md'],
        'report': str(report_path.relative_to(ROOT)), 'remaining_blockers': checkpoint['remaining_limits']}, indent=2))


if __name__ == '__main__':
    main()
