"""Capture native output without PowerShell reclassifying stderr warnings."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

root=Path(__file__).resolve().parents[1]
script=(root/sys.argv[1]).resolve()
log=(root/sys.argv[2]).resolve()
assert script.is_relative_to(root/'scripts') and script.is_file()
assert log.is_relative_to(root/'data/audit')
started=datetime.now(timezone.utc)
with log.open('xb') as f:
    process=subprocess.run([sys.executable,'-u',str(script),*sys.argv[3:]],cwd=root,stdout=f,stderr=subprocess.STDOUT)
result={'script':str(script.relative_to(root)),'arguments':sys.argv[3:],
        'returncode':process.returncode,'started_at_utc':started.isoformat(),
        'ended_at_utc':datetime.now(timezone.utc).isoformat(),'log':str(log.relative_to(root))}
with log.with_suffix('.process.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
print(json.dumps(result))
raise SystemExit(process.returncode)
