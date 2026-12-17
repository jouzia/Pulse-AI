param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

$envFile = Join-Path $Root ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $Root ".env.example") $envFile
}

$feEnvFile = Join-Path $Root "frontend\.env.local"
if (-not (Test-Path $feEnvFile)) {
    Copy-Item (Join-Path $Root "frontend\.env.local.example") $feEnvFile
}

$pythonExe = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$env:LOCAL_PROTOTYPE = "true"
$env:DATABASE_URL = "sqlite+aiosqlite:///./pulse_local.db"
$env:REDIS_URL = "memory://"
$env:LOCAL_RETRY_MAX_DELAY_SECONDS = "1.5"

Write-Host "Starting Pulse API on http://127.0.0.1:$BackendPort (local prototype mode)..."
$backendProc = Start-Process -FilePath $pythonExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory (Join-Path $Root "backend") `
    -PassThru

try {
    Write-Host "Starting Pulse Dashboard on http://localhost:$FrontendPort ..."
    Push-Location (Join-Path $Root "frontend")
    $env:PORT = "$FrontendPort"
    npm run dev
} finally {
    Pop-Location -ErrorAction SilentlyContinue
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
