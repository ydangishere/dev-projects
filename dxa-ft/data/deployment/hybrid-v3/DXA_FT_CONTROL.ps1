param(
    [ValidateSet("start","stop","status")]
    [string]$Action = "status"
)

$ErrorActionPreference = "Stop"

$Deploy = $PSScriptRoot
$Root = (Resolve-Path (Join-Path $Deploy "..\..\..")).Path
$Python = Join-Path $Root ".venv-ft\Scripts\python.exe"

$ApiConfig = Join-Path $Deploy "fastapi_v2_config.json"
if (!(Test-Path $ApiConfig)) {
    $ApiConfig = Join-Path $Deploy "fastapi_config.json"
}

$Config = Get-Content $ApiConfig -Raw | ConvertFrom-Json
$ApiPort = [int]$Config.port
$UiPort = 8021

$ApiUrl = "http://127.0.0.1:$ApiPort"
$UiUrl = "http://127.0.0.1:$UiPort"

$ApiModule = "fastapi_app_v2:app"
$UiScript = Join-Path $Deploy "ui_server.py"
$Html = Join-Path $Deploy "index.html"

function Test-Ready([string]$Url) {
    try {
        $r = Invoke-RestMethod -Uri $Url -TimeoutSec 5
        return ($r.status -eq "ready")
    }
    catch {
        return $false
    }
}

function Wait-Ready([string]$Url, [int]$TimeoutSeconds) {
    for ($i = 0; $i -lt $TimeoutSeconds; $i += 5) {
        if (Test-Ready $Url) { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}

function Find-DXAProcesses([string]$Pattern) {
    return @(
        Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
        Where-Object {
            $_.CommandLine -and
            $_.CommandLine -like "*$Pattern*"
        }
    )
}

function Stop-DXAProcesses([string]$Pattern) {
    $Processes = Find-DXAProcesses $Pattern

    foreach ($Process in $Processes) {
        Write-Host "Stopping PID $($Process.ProcessId)"
        & taskkill.exe /PID $Process.ProcessId /T /F 2>&1 |
            Out-Null
    }
}

if ($Action -eq "stop") {
    # Stop frontend before backend.
    Stop-DXAProcesses "ui_server.py"
    Stop-DXAProcesses $ApiModule

    Start-Sleep -Seconds 3

    Write-Host "DXA-FT STOP REQUEST COMPLETED"
}

if ($Action -eq "start") {

    if (!(Test-Path $Python)) { throw "Python missing." }

    # Start API only if it is not already ready.
    if (!(Test-Ready "$ApiUrl/ready")) {

        Write-Host "Starting DXA-FT FastAPI..."

        $env:DXA_CONFIG = $ApiConfig

        Start-Process `
            -FilePath $Python `
            -ArgumentList @(
                "-u", "-m", "uvicorn",
                "fastapi_app_v2:app",
                "--host", "127.0.0.1",
                "--port", "$ApiPort",
                "--workers", "1",
                "--log-level", "info"
            ) `
            -WorkingDirectory $Deploy `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $Deploy "managed_api.log") `
            -RedirectStandardError (Join-Path $Deploy "managed_api_error.log") |
            Out-Null

        if (!(Wait-Ready "$ApiUrl/ready" 600)) {
            throw "FastAPI did not become ready within 10 minutes."
        }
    }
    else {
        Write-Host "FastAPI already running."
    }

    # Start frontend only after API readiness.
    if (!(Test-Ready "$UiUrl/api/ready")) {

        Write-Host "Starting DXA-FT frontend..."

        Start-Process `
            -FilePath $Python `
            -ArgumentList @(
                "-u",
                $UiScript,
                $ApiUrl,
                "$UiPort",
                $Html
            ) `
            -WorkingDirectory $Deploy `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $Deploy "managed_ui.log") `
            -RedirectStandardError (Join-Path $Deploy "managed_ui_error.log") |
            Out-Null

        if (!(Wait-Ready "$UiUrl/api/ready" 60)) {
            throw "Frontend did not become ready."
        }
    }
    else {
        Write-Host "Frontend already running."
    }

    Write-Host "DXA-FT START COMPLETED"
}

# Final status.
$ApiOK = Test-Ready "$ApiUrl/ready"
$UIOK = Test-Ready "$UiUrl/api/ready"

Write-Host ""
Write-Host "========== DXA-FT STATUS ==========" -ForegroundColor Cyan
Write-Host "Backend:  $(if ($ApiOK) {'PASS'} else {'FAIL'})"
Write-Host "Frontend: $(if ($UIOK) {'PASS'} else {'FAIL'})"
Write-Host "API: $ApiUrl"
Write-Host "UI:  $UiUrl"
Write-Host "Swagger: $ApiUrl/docs"
Write-Host "==================================="

if ($Action -ne "stop" -and (!$ApiOK -or !$UIOK)) {
    exit 1
}

if ($Action -eq "stop" -and ($ApiOK -or $UIOK)) {
    exit 1
}

exit 0