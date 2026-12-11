"""Create an immutable, allowlisted CPU service bundle from an existing index.

No corpus rebuild, training, network access or production deployment occurs.
"""
import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import ROOT, DEFAULT_RELEASE, sha, write_json
from hybrid.search import SearchIndex

INDEX_FILES = {'config.json', 'components.npy', 'documents.json', 'idf.npy',
               'lexical.npz', 'vectors.npy', 'vocabulary.json'}


def package(output):
    output = Path(output).resolve()
    if not output.is_relative_to((ROOT / 'data/deployment').resolve()):
        raise ValueError('Bundle output must be inside data/deployment; sources are read-only')
    if output.exists():
        raise FileExistsError('Preserve existing bundle; choose a new output directory')
    index = SearchIndex(DEFAULT_RELEASE)  # Verify hashes and protected-group boundary.
    if set(index.config['artifact_sha256']) != INDEX_FILES - {'config.json'}:
        raise ValueError('Unexpected index payload; review allowlist before packaging')
    paths = [*sorted((ROOT / 'hybrid').glob('*.py')),
             ROOT / 'scripts/run_hybrid.ps1', ROOT / 'requirements-hybrid.lock.txt',
             ROOT / 'Dockerfile.hybrid', ROOT / 'compose.hybrid.yaml', ROOT / '.dockerignore',
             DEFAULT_RELEASE / 'chunks.jsonl', DEFAULT_RELEASE / 'retention_manifest.json',
             *(DEFAULT_RELEASE / 'index' / name for name in sorted(INDEX_FILES))]
    payload = output / 'payload'
    payload.mkdir(parents=True)
    for source in paths:
        destination = payload / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    (payload / 'README.md').write_text('''# DXA-FT portable CPU retrieval service

Stage 7 local smoke bundle; production quality is NOT approved. Stage 8 has not
started. Existing failed V5 generative advice is disabled. This bundle serves
reviewed source extracts with citations; uncertain evidence causes abstention.

Use Python 3.12. From this extracted directory:

    python -m venv .venv-hybrid
    .venv-hybrid/Scripts/python.exe -m pip install -r requirements-hybrid.lock.txt
    powershell -File scripts/run_hybrid.ps1

On Linux/macOS, activate .venv-hybrid/bin/activate, install the same lock file,
then run python -m uvicorn hybrid.api:app --host 127.0.0.1 --port 8000 --workers 1.
Use http://127.0.0.1:8000/docs for search and answer requests.
Installation requires cached wheels or a package mirror; inference is offline.
Dependencies are not bundled. The optional GPU adapter is not included.

Docker/Compose files are included for a later authorized deployment stage;
container execution and public deployment have not been verified.
Original archives, protected splits and model weights stay in protected source
storage. Their omission from this runtime package does not delete source data.
100% source byte retention is not full semantic coverage of opaque media.
''', encoding='utf-8')
    manifest = {'status': 'PACKAGED_NOT_DEPLOYED', 'stage_8_started': False,
                'release': 'data/hybrid/v2', 'chunks': len(index.chunks),
                'vectors': len(index.docs), 'dimensions': index.config['dimensions'],
                'files': [{'path': p.relative_to(payload).as_posix(), 'bytes': p.stat().st_size,
                           'sha256': sha(p)} for p in sorted(payload.rglob('*')) if p.is_file()]}
    write_json(payload / 'bundle_manifest.json', manifest)
    archive = output / 'dxa-ft-hybrid-cpu.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(payload.rglob('*')):
            if path.is_file():
                bundle.write(path, path.relative_to(payload).as_posix())
    write_json(output / 'package_result.json', {'status': 'PASS', 'archive_sha256': sha(archive),
               'archive_bytes': archive.stat().st_size, 'payload_files': len(manifest['files']) + 1,
               'stage_8_started': False})
    return archive


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    print(package(parser.parse_args().output))
