<#
.SYNOPSIS
    Starts the local ForensIQ India backend and frontend on localhost.

.DESCRIPTION
    Validates prerequisites and launches FastAPI (127.0.0.1:8000) and the React
    frontend (127.0.0.1:5173). Does not install dependencies, rebuild analytical
    datasets, or retrain models.

.PARAMETER Dev
    Use the Vite development server instead of serving the built frontend/dist bundle.

.PARAMETER CheckOnly
    Verify prerequisites and exit without starting background servers.
#>
[CmdletBinding()]
param(
    [switch]$Dev,
    [switch]$CheckOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$DataRoot = if ($env:FORENSIQ_ROOT) { $env:FORENSIQ_ROOT } else { Join-Path $RepoRoot ".local-data" }
$ManifestPath = Join-Path $DataRoot "analytics\phase_1d\output_manifest.json"
$FrontendDir = Join-Path $RepoRoot "frontend"
$NodeModules = Join-Path $FrontendDir "node_modules"
$DistIndex = Join-Path $FrontendDir "dist\index.html"

$Missing = @()
if (-not (Test-Path $PythonExe)) {
    $Missing += "Python virtual environment not found: .venv\Scripts\python.exe"
}
if (-not (Test-Path $ManifestPath)) {
    $Missing += "Analytical output manifest not found under configured data root (expected analytics\phase_1d\output_manifest.json). Run analytics.pipeline first."
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    $Missing += "npm.cmd not found on PATH. Install Node.js 20+ and re-run."
}
if (-not (Test-Path $NodeModules)) {
    $Missing += "Frontend dependencies not found: frontend\node_modules. Run 'cd frontend; npm install' first."
}

if ($Missing.Count -gt 0) {
    Write-Host "ForensIQ startup prerequisite check failed:" -ForegroundColor Red
    foreach ($Item in $Missing) {
        Write-Host "  - $Item" -ForegroundColor Red
    }
    exit 1
}

$UsePreview = (-not $Dev) -and (Test-Path $DistIndex)
$FrontendMode = if ($UsePreview) { "production preview (frontend/dist)" } else { "Vite dev server" }
$FrontendArgs = if ($UsePreview) {
    "/c npm.cmd run preview"
} else {
    "/c npm.cmd run dev -- --host 127.0.0.1 --port 5173"
}

Write-Host "Prerequisites OK." -ForegroundColor Green
Write-Host "  Backend URL : http://127.0.0.1:8000 (API docs: /docs)"
Write-Host "  Frontend URL: http://127.0.0.1:5173 ($FrontendMode)"
if ($env:FORENSIQ_SQLITE_PATH) {
    Write-Host "  SQLite DB   : custom FORENSIQ_SQLITE_PATH configured"
} else {
    Write-Host "  SQLite DB   : default (.local-data\app\investigations.sqlite3)"
}

if ($CheckOnly) {
    exit 0
}

Write-Host ""
Write-Host "Starting FastAPI backend and frontend..."
Write-Host "Press Ctrl+C in this window to stop both processes." -ForegroundColor Cyan
Write-Host ""

$BackendProc = $null
$FrontendProc = $null
try {
    $BackendProc = Start-Process -FilePath $PythonExe `
        -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $RepoRoot `
        -NoNewWindow `
        -PassThru

    $FrontendProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList $FrontendArgs `
        -WorkingDirectory $FrontendDir `
        -NoNewWindow `
        -PassThru

    Start-Sleep -Seconds 2
    if ($BackendProc.HasExited) {
        throw "Backend exited immediately with code $($BackendProc.ExitCode). Check if port 8000 is already in use."
    }
    if ($FrontendProc.HasExited) {
        throw "Frontend exited immediately with code $($FrontendProc.ExitCode). Check if port 5173 is already in use."
    }

    Write-Host "ForensIQ is running at http://127.0.0.1:5173" -ForegroundColor Green
    Write-Host "To stop from another terminal: Stop-Process -Id $($BackendProc.Id), $($FrontendProc.Id) -Force"
    while (-not $BackendProc.HasExited -and -not $FrontendProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }
    if ($BackendProc.HasExited) {
        Write-Host "Backend process exited with code $($BackendProc.ExitCode)." -ForegroundColor Yellow
    }
    if ($FrontendProc.HasExited) {
        Write-Host "Frontend process exited with code $($FrontendProc.ExitCode)." -ForegroundColor Yellow
    }
}
finally {
    foreach ($Proc in @($FrontendProc, $BackendProc)) {
        if ($null -ne $Proc -and -not $Proc.HasExited) {
            & taskkill.exe /PID $Proc.Id /T /F *> $null
        }
    }
    Write-Host "ForensIQ processes stopped." -ForegroundColor Cyan
}
