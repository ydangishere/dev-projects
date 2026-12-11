"""Development retrieval probes, NOT held-out model validation or test evaluation."""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import DEFAULT_RELEASE, write_json, load_lines
from hybrid.search import SearchIndex
from hybrid.service import HybridService

# Authored before inspecting retrieval results. Source-known development queries.
PROBES = [
    ('C25', 'Lắp LED báo rẽ làm cả xi nhan bên trái lẫn bên phải sáng cùng lúc'),
    ('C27', 'Bình Yoshimura kéo ga đột ngột thì tắt máy, lên ga chậm lại được'),
    ('C28', 'Bình Yoshimura buông tay ga nhưng máy vẫn treo ga'),
    ('C65', 'Raider nguyên bản mất ralenti sau khi làm sạch buồng đốt'),
    ('C81', 'Lốp không ruột cán đinh rồi xì hơi xử lý thế nào'),
    ('C01', 'Để xe lâu thấy xăng rỉ ra từ bình xăng con'),
    ('C90', 'Tự mài miệng lốc để lên lòng độ xong bị rò nhớt'),
    ('C92', 'Úp hai lốc lại làm cốt số quay nặng và bó'),
    ('C113', 'Gic lơ phụ Mikuni TM24 khó tháo mở'),
    ('C37', 'Heo số của bộ số độ thiếu rãnh nên không báo số N'),
    ('C31', 'Tay nắm ga bị xoay và rơ'),
    ('C20', 'Lá khóa ốc bánh cam chạy một thời gian thì gãy'),
]


def main():
    index = SearchIndex(DEFAULT_RELEASE)
    results = []
    for cid, q in PROBES:
        start = time.perf_counter()
        hits = index.search(q, 5)
        ids = [h['chunk'].get('case_id') for h in hits]
        results.append({'case_id': cid, 'query': q, 'top5_case_ids': ids,
            'hit_at_1': ids[0] == cid if ids else False, 'hit_at_5': cid in ids,
            'latency_ms': round((time.perf_counter() - start) * 1000, 2)})
    svc = HybridService.__new__(HybridService)
    svc.index = index
    exact = []
    for row in load_lines(DEFAULT_RELEASE / 'sft/train.jsonl'):
        result = svc.answer(row['question'])
        exact.append({'case_id': row['case_id'], 'abstained': result['abstained'],
                      'exact_source_answer': result['answer'] == row['answer']})
    report = {'evaluation_type': 'source-known development retrieval probes, not held-out generalization',
        'paraphrase_queries': len(results), 'recall_at_1': sum(r['hit_at_1'] for r in results)/len(results),
        'recall_at_5': sum(r['hit_at_5'] for r in results)/len(results), 'paraphrase_results': results,
        'exact_training_question_lookup_count': len(exact),
        'exact_training_answer_matches': sum(r['exact_source_answer'] for r in exact),
        'exact_training_question_abstentions': sum(r['abstained'] for r in exact), 'exact_lookup_results': exact,
        'model_quality': 'unchanged historical V5 FAIL; no V5 validation repeated',
        'acceptance_threshold_changed': False, 'heldout_answers_read': False}
    write_json(DEFAULT_RELEASE / 'retrieval_evaluation.json', report)
    print(json.dumps({k:v for k,v in report.items() if k not in {'paraphrase_results','exact_lookup_results'}}, indent=2))


if __name__ == '__main__':
    main()
