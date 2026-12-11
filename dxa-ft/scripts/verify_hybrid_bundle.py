"""Verify and exercise an extracted CPU bundle over real loopback HTTP.

Uses existing local Python packages, no installs or external calls. Source-known
development probes are separate from model evaluation and held-out test data.
"""
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, sha, write_json, load_lines
from scripts.evaluate_hybrid import PROBES


def verify(archive, output):
    archive, output = Path(archive).resolve(), Path(output).resolve()
    if not output.is_relative_to((ROOT / 'data/audit').resolve()):
        raise ValueError('Verification output must be inside data/audit')
    output.mkdir(parents=True, exist_ok=False)
    extracted = output / 'extracted'
    with zipfile.ZipFile(archive) as bundle:
        manifest = json.loads(bundle.read('bundle_manifest.json'))
        entries = manifest['files']
        names = [row['path'] for row in entries] + ['bundle_manifest.json']
        assert len(names) == len(set(names))
        assert sorted(bundle.namelist()) == sorted(names)
        for name in names:
            path = PurePosixPath(name)
            assert not path.is_absolute() and '..' not in path.parts and '\\' not in name and ':' not in name
            destination = extracted / name
            assert destination.resolve().is_relative_to(extracted.resolve())
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(bundle.read(name))
        for row in entries:
            path = extracted / row['path']
            assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
    assert not (extracted / 'data/hybrid/v2/sft').exists()
    assert not (extracted / 'data/hybrid/v2/archive').exists()
    assert not (extracted / 'models').exists()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    env = dict(os.environ)
    for key in ('PYTHONPATH', 'DXA_MODEL_PYTHON', 'DXA_RELEASE'):
        env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    base = f'http://127.0.0.1:{port}'
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, body=None):
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
        with opener.open(req, timeout=30) as response:
            return json.load(response)

    report = {'status': 'FAIL', 'archive_sha256': sha(archive), 'payload_files': len(names),
              'stage_8_started': False, 'network': 'loopback only', 'server_stopped': False}
    start = time.perf_counter()
    with (output / 'server.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen([sys.executable, '-B', '-m', 'uvicorn', 'hybrid.api:app',
            '--host', '127.0.0.1', '--port', str(port), '--workers', '1'],
            cwd=extracted, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            deadline = time.monotonic() + 45
            while True:
                if process.poll() is not None:
                    raise RuntimeError('Packaged service exited; inspect server.log')
                try:
                    ready = request('/ready')
                    break
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Packaged service startup exceeded 45 seconds')
                    time.sleep(0.2)
            assert ready['status'] == 'ready' and not ready['production_quality_approved']
            assert ready['chunks'] == manifest['chunks'] and ready['indexed_vectors'] == manifest['vectors']
            assert request('/health')['status'] == 'ok'
            assert '/answer' in request('/openapi.json')['paths']
            probes = []
            for case_id, question in PROBES:
                tick = time.perf_counter()
                hits = request('/search', {'question': question})['results']
                ids = [hit['chunk'].get('case_id') for hit in hits]
                probes.append({'case_id': case_id, 'hit_at_1': bool(ids and ids[0] == case_id),
                               'hit_at_5': case_id in ids, 'latency_ms': round((time.perf_counter()-tick)*1000, 2)})
            # Eligible reviewed chunks only; no split file is present or opened.
            reviewed = [r for r in load_lines(extracted / 'data/hybrid/v2/chunks.jsonl')
                        if r['kind'] == 'reviewed_qa']
            matches = 0
            for row in reviewed:
                result = request('/answer', {'question': row['question'], 'top_k': 1})
                assert not result['abstained'] and result['answer'] == row['answer'] and result['sources']
                matches += 1
            result = request('/answer', {'question': reviewed[0]['question'], 'use_model': True})
            assert result['answer'] == reviewed[0]['answer']
            assert result['model_status'] == 'disabled_previous_adapter_quality_failed'
            for source in result['sources']:
                assert request('/chunks/' + source['chunk_id'])['answer'] == result['answer']
            absent = request('/answer', {'question': 'zzqxxvvnnq123456789'})
            assert absent['abstained'] and not absent['sources']
            for path, body, expected in [('/search', {'question': ' '}, 422),
                                         ('/chunks/missing', None, 404), ('/archive/anything', None, 404)]:
                try:
                    request(path, body)
                except urllib.error.HTTPError as error:
                    assert error.code == expected
                else:
                    raise AssertionError('Expected HTTP error ' + str(expected))
            report.update(status='PASS', ready=ready, reviewed_exact_queries=len(reviewed),
                          exact_matches=matches, paraphrase_probes=probes,
                          hit_at_1=sum(p['hit_at_1'] for p in probes), hit_at_5=sum(p['hit_at_5'] for p in probes),
                          citations_resolve=True, unsupported_abstention=True,
                          request_bounds=True, archive_unserved=True, disabled_model_fallback=True,
                          scope='Packaged CPU runtime using existing dependencies; not a clean dependency install or container run',
                          evaluation='source-known development regression; no held-out model evaluation')
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
            report.update(server_stopped=process.poll() is not None, seconds=round(time.perf_counter()-start, 2))
            write_json(output / 'result.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'paraphrase_probes'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.archive, args.output)
