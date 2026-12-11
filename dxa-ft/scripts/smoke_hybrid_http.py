"""Actual loopback HTTP smoke including the optional local fine-tuned adapter."""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import DEFAULT_RELEASE, write_json


def request(base, path, body=None):
    payload = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
    req = urllib.request.Request(base + path, data=payload, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=150) as response:
        return json.load(response)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8765')
    parser.add_argument('--with-model', action='store_true')
    parser.add_argument('--output', type=Path, default=DEFAULT_RELEASE / 'http_smoke.json')
    args = parser.parse_args()
    question = 'Gắn đèn LED báo xi nhan thì hai xi nhan trái phải cùng sáng'
    start = time.perf_counter()
    health = request(args.base_url, '/health')
    ready = request(args.base_url, '/ready')
    search = request(args.base_url, '/search', {'question': question})
    answer = request(args.base_url, '/answer', {'question': question})
    absent = request(args.base_url, '/answer', {'question': 'zzqxxvvnnq123456789'})
    assert health['status'] == 'ok' and ready['status'] == 'ready'
    assert search['results'] and not answer['abstained'] and answer['sources']
    assert absent['abstained'] and not absent['sources']
    report = {'status': 'PASS', 'transport': 'real loopback HTTP/uvicorn', 'health': health, 'ready': ready,
        'search_results': len(search['results']), 'supported_answer_citations': len(answer['sources']),
        'unsupported_question_abstained': absent['abstained'], 'adapter_attempted': args.with_model}
    if args.with_model:
        model_start = time.perf_counter()
        model_answer = request(args.base_url, '/answer', {'question': question, 'use_model': True})
        assert model_answer['answer'] == answer['answer'] and model_answer['sources'] == answer['sources']
        report.update(adapter_status=model_answer['model_status'], adapter_mode=model_answer['mode'],
                      adapter_seconds=round(time.perf_counter() - model_start, 2),
                      fallback_preserved_grounding=True)
    report['seconds'] = round(time.perf_counter() - start, 2)
    write_json(args.output, report)
    print(json.dumps(report, indent=2))
