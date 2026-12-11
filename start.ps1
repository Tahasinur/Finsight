# Fast single-server run: builds the React app, then FastAPI serves it on one port.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not $env:FINSIGHT_DB_PATH -and (Test-Path "data\local_dev.sqlite3")) { $env:FINSIGHT_DB_PATH = "$PSScriptRoot\data\local_dev.sqlite3" }
Push-Location frontend
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit 1 }
Pop-Location
Write-Host "FinSight is starting at http://127.0.0.1:8000  (Ctrl+C to stop)"
& ".\.venv\Scripts\python.exe" -m uvicorn api.main:create_app --factory --port 8000
