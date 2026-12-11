import hashlib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RELEASE = ROOT / 'data/hybrid/v2'
BOUNDARY = ROOT / 'data/audit/coverage_resume/20261208T060135Z'


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def normalize(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', normalize(text))
                   if unicodedata.category(c) != 'Mn').replace('đ', 'd')


def words(text):
    return set(re.findall(r'\w+', fold(text)))


def load_lines(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        return [json.loads(line) for line in stream if line.strip()]
