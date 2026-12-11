"""Recompute release format/token integrity in existing tokenizer environment."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, DEFAULT_RELEASE, load_lines, read_json, write_json
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained(ROOT / 'models/Qwen2.5-3B-Instruct', local_files_only=True)
rows = load_lines(DEFAULT_RELEASE / 'sft/train.jsonl')
lengths = []
for r in rows:
    full = tokenizer.apply_chat_template(r['messages'], tokenize=False, add_generation_prompt=False)
    prefix = tokenizer.apply_chat_template(r['messages'][:-1], tokenize=False, add_generation_prompt=True)
    ids = tokenizer(full, add_special_tokens=False)['input_ids']
    prompt = tokenizer(prefix, add_special_tokens=False)['input_ids']
    assert ids[:len(prompt)] == prompt and len(prompt) < len(ids) <= 512
    assert full == r['text'] and len(ids) == r['token_count']
    lengths.append({'case_id': r['case_id'], 'tokens': len(ids)})
result = {'status': 'PASS', 'records': len(rows), 'max_tokens': max(r['tokens'] for r in lengths),
          'rows': lengths, 'heldout_decoded': False, 'training_started': False}
write_json(DEFAULT_RELEASE / 'sft/token_verification.json', result)
print(json.dumps({k:v for k,v in result.items() if k != 'rows'}))
