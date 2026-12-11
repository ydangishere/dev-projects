import json
import os
import subprocess
import threading
from pathlib import Path

from .common import ROOT, normalize, words
from .search import SearchIndex

STOP = words('xe máy bị khi thì là và của cho có một các để trong tại sao làm thế nào với không cách xử lý kiểm tra')
ABSTAIN = 'Chưa đủ bằng chứng đã kiểm chứng để đưa ra hướng dẫn sửa chữa cho câu hỏi này. Cần xác nhận loại xe, triệu chứng và điều kiện xảy ra.'


class HybridService:
    def __init__(self, release, model_python=None):
        self.index = SearchIndex(release)
        self.model_python = model_python
        self.model_lock = threading.Lock()
        self.model_status = 'disabled_previous_adapter_quality_failed' if not model_python else 'configured_not_loaded'

    def model_select(self, question, hits):
        if not self.model_python:
            return None, 'disabled_previous_adapter_quality_failed'
        if not self.model_lock.acquire(blocking=False):
            return None, 'busy_retrieval_fallback'
        try:
            request = {'question': question, 'evidence': [{'id': h['chunk']['chunk_id'],
                        'text': h['chunk']['text']} for h in hits]}
            env = {**os.environ, 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1', 'PYTHONIOENCODING': 'utf-8'}
            result = subprocess.run([str(self.model_python), '-B', str(ROOT / 'scripts/hybrid_model_worker.py')],
                input=json.dumps(request, ensure_ascii=False), capture_output=True, text=True, encoding='utf-8',
                timeout=120, cwd=ROOT, env=env)
            if result.returncode != 0:
                self.model_status = 'failed_retrieval_fallback'
                return None, self.model_status
            output = json.loads(result.stdout)
            selected = output.get('selected_id') if isinstance(output, dict) else None
            if not isinstance(selected, str) or selected not in {h['chunk']['chunk_id'] for h in hits}:
                self.model_status = 'invalid_selection_retrieval_fallback'
                return None, self.model_status
            self.model_status = 'loaded_selection_only_quality_unapproved'
            return selected, self.model_status
        except (OSError, subprocess.TimeoutExpired, ValueError):
            self.model_status = 'unavailable_retrieval_fallback'
            return None, self.model_status
        finally:
            self.model_lock.release()

    @staticmethod
    def relevant(question, hit):
        target = hit['chunk'].get('question', '')
        q, t = words(question) - STOP, words(target) - STOP
        overlap = len(q & t) / max(1, len(q))
        # Fixed conservative heuristic, not a calibrated probability.
        return (normalize(question) == normalize(target) or
                (len(q & t) >= 3 and overlap >= 0.65 and hit['lexical_score'] >= 0.18))

    def answer(self, question, top_k=5, use_model=False):
        evidence = self.index.search(question, top_k)
        # Display limits must never hide contradictions or change answer eligibility.
        # This scans the small reviewed subset, without exposing additional results.
        reviewed = self.index.search(question, None, reviewed_only=True)
        candidates = [h for h in reviewed if self.relevant(question, h)]
        status = 'not_requested'
        chosen = candidates[0] if candidates else None
        # Check every eligible group, including groups the adapter could select.
        variants = {}
        for hit in candidates:
            row = hit['chunk']
            variants.setdefault(normalize(row['question']), set()).add(normalize(row['answer']))
        conflict = any(len(answers) > 1 for answers in variants.values())
        if conflict:
            chosen = None
        if use_model and chosen:
            selected, status = self.model_select(question, candidates[:3])
            if selected:
                chosen = next(h for h in candidates if h['chunk']['chunk_id'] == selected)
        answer = chosen['chunk']['answer'] if chosen else ABSTAIN
        sources = chosen['sources'] if chosen else []
        return {'answer': answer, 'abstained': chosen is None,
                'reason': 'conflicting_reviewed_evidence' if conflict else ('supported_source_extract' if chosen else 'insufficient_reviewed_evidence'),
                'mode': 'adapter_evidence_selection' if status.startswith('loaded_') else 'retrieval_extract',
                'model_status': status, 'sources': sources, 'evidence': evidence,
                'confidence': 'source_text_reviewed_not_expert_verified' if chosen else 'insufficient',
                'limitations': ['Trích nguyên văn QA đã được rà soát theo nguồn; chưa phải xác nhận độc lập của chuyên gia.',
                    'Các bản ghi chưa kiểm chứng và các phiên bản khác chỉ là tài liệu tham khảo, không phải chỉ dẫn sửa chữa.',
                    'Adapter V5 chưa đạt cổng chất lượng; văn bản do mô hình tự sinh không được đưa ra làm hướng dẫn.']}
