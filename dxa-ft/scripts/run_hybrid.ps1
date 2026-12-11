param([int]$Port = 8000, [switch]$EnableAdapter)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$apiPython = $env:DXA_API_PYTHON
if (-not $apiPython) {
    $localPython = Join-Path $projectRoot '.venv-hybrid/Scripts/python.exe'
    $existingPython = Join-Path (Split-Path -Parent $projectRoot) 'dxa-automative-agent_dana/.venv/Scripts/python.exe'
    if (Test-Path -LiteralPath $localPython) { $apiPython = $localPython }
    elseif (Test-Path -LiteralPath $existingPython) { $apiPython = $existingPython }
    else { throw 'Set DXA_API_PYTHON or install requirements-hybrid.lock.txt into .venv-hybrid.' }
}
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
if ($EnableAdapter) {
    $env:DXA_MODEL_PYTHON = Join-Path $projectRoot '.venv-ft/Scripts/python.exe'
} else {
    Remove-Item Env:DXA_MODEL_PYTHON -ErrorAction SilentlyContinue
}
& $apiPython -B -m uvicorn hybrid.api:app --host 127.0.0.1 --port $Port --workers 1
exit $LASTEXITCODE
