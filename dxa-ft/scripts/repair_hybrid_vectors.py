"""Repair initial numerical null projections without rerunning corpus/LSA fit."""
import json
import shutil
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, read_json, write_json, sha
from hybrid.search import normalize_vectors

DEFAULT_RELEASE = ROOT / 'data/hybrid/v1'  # Historical draft repair only; never touch current release.
target = DEFAULT_RELEASE / 'index'
audit = DEFAULT_RELEASE / 'initial_vector_audit'
audit.mkdir(exist_ok=True)
for name in ['vectors.npy', 'config.json']:
    if not (audit / name).exists():
        shutil.copyfile(target / name, audit / name)
if not (audit / 'tests_initial.xml').exists():
    shutil.copyfile(DEFAULT_RELEASE / 'tests.xml', audit / 'tests_initial.xml')
vectors = normalize_vectors(np.load(audit / 'vectors.npy', allow_pickle=False))
temporary = target / 'vectors.repaired.npy'
np.save(temporary, vectors, allow_pickle=False)
temporary.replace(target / 'vectors.npy')
config = read_json(target / 'config.json')
config['zero_vectors'] = int((np.linalg.norm(vectors, axis=1) == 0).sum())
config['zero_projection_policy'] = 'norm <= 1e-6 maps to zero; lexical search and chunk lookup remain available'
config['artifact_sha256']['vectors.npy'] = sha(target / 'vectors.npy')
write_json(target / 'config.json', config)
print(json.dumps({'repair': 'zeroed near-null float32 projections; no LSA refit', 'zero_vectors': config['zero_vectors']}))
