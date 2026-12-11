import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hybrid.common import DEFAULT_RELEASE
from hybrid.search import build_index

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--release', type=Path, default=DEFAULT_RELEASE)
    args = parser.parse_args()
    print(json.dumps(build_index(args.release), indent=2))
